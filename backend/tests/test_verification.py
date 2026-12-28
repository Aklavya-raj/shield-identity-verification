from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.tests.conftest import Desk, code


def test_challenge_works_once(desk: Desk) -> None:
    challenge = desk.challenge(desk.session())
    assert desk.consume(challenge).status_code == 200
    repeat = desk.consume(challenge)
    assert (repeat.status_code, code(repeat)) == (409, "challenge_already_used")
    refusals = [e["reason"] for e in desk.audit() if e["action"] == "challenge_refused"]
    assert refusals == ["challenge_already_used"]


def test_only_one_of_several_simultaneous_replies_succeeds(desk: Desk) -> None:
    challenge = desk.challenge(desk.session())
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(pool.map(lambda _: desk.consume(challenge), range(8)))
    assert sorted(r.status_code for r in replies) == [200] + [409] * 7


def test_simultaneous_registrations_keep_one_record_and_an_intact_log(desk: Desk) -> None:
    body = {"reference": "DEMO-RACE", "display_name": "Test Person"}
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(
            pool.map(
                lambda _: desk.client.post("/students", json=body, headers=desk.headers), range(8)
            )
        )
    assert sorted(r.status_code for r in replies) == [201] + [409] * 7
    assert desk.client.get("/audit-events/check", headers=desk.headers).json()["valid"]


def test_challenge_expires(desk: Desk) -> None:
    challenge = desk.challenge(desk.session())
    desk.clock.advance(seconds=60)
    assert code(desk.consume(challenge)) == "challenge_expired"


def test_new_challenge_replaces_the_unused_one(desk: Desk) -> None:
    session = desk.session()
    first, second = desk.challenge(session), desk.challenge(session)
    assert first["nonce"] != second["nonce"]
    assert code(desk.consume(first)) == "challenge_expired"
    assert desk.consume(second).status_code == 200


def test_wrong_reply_does_not_use_up_the_challenge(desk: Desk) -> None:
    challenge = desk.challenge(desk.session())
    assert code(desk.consume(challenge, nonce="wrong")) == "challenge_mismatch"
    assert desk.consume(challenge).status_code == 200


def test_challenge_belongs_to_its_session(desk: Desk) -> None:
    challenge = desk.challenge(desk.session())
    reply = desk.consume({**challenge, "session_id": desk.session()})
    assert (reply.status_code, code(reply)) == (404, "challenge_not_found")


@pytest.mark.parametrize(
    ("situation", "result", "reason"),
    [
        ("active", "REVIEW", "holder_proof_not_available"),
        ("expired", "DENY", "credential_expired"),
        ("revoked", "DENY", "credential_revoked"),
        ("forged", "DENY", "signature_invalid"),
    ],
)
def test_decision_never_grants_in_this_phase(
    desk: Desk, situation: str, result: str, reason: str
) -> None:
    credential_id = desk.credential(hours=1)["id"]
    document = desk.document(credential_id)
    if situation == "expired":
        desk.clock.advance(hours=1)
    elif situation == "revoked":
        desk.revoke(credential_id)
    elif situation == "forged":
        document["payload"] = document["payload"].replace('"version":1', '"version":2')
    decision = desk.decide(desk.session(), document)
    assert decision.status_code == 201
    assert (decision.json()["result"], decision.json()["reason"]) == (result, reason)
    # A forged document must not be recorded against the real credential.
    assert decision.json()["credential_id"] == (None if situation == "forged" else credential_id)


def test_client_cannot_supply_a_result(desk: Desk) -> None:
    session, credential = desk.session(), desk.credential()
    reply = desk.client.post(
        f"/verification-sessions/{session}/decision",
        json={"credential": desk.document(credential["id"]), "result": "GRANT"},
    )
    assert reply.status_code == 422
    assert desk.client.get(f"/verification-sessions/{session}").json()["decision"] is None


def test_session_has_one_final_decision(desk: Desk) -> None:
    session, document = desk.session(), desk.document(desk.credential()["id"])
    first = desk.decide(session, document).json()
    assert code(desk.decide(session, document)) == "session_decided"
    stored = desk.client.get(f"/verification-sessions/{session}").json()
    assert (stored["state"], stored["decision"]) == ("decided", first)
    late = desk.client.post(f"/verification-sessions/{session}/challenges")
    assert code(late) == "session_decided"


def test_expired_session_accepts_nothing(desk: Desk) -> None:
    session, document = desk.session(), desk.document(desk.credential()["id"])
    desk.clock.advance(minutes=10)
    assert desk.client.get(f"/verification-sessions/{session}").json()["state"] == "expired"
    assert code(desk.decide(session, document)) == "session_expired"
    late = desk.client.post(f"/verification-sessions/{session}/challenges")
    assert code(late) == "session_expired"
