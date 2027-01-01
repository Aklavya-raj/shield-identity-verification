"""Phase 4 checkpoint: one success, one refused repeat, and simultaneous replies
with at most one success."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from backend.config import Settings
from backend.policy import engine
from backend.services import credential_checks
from backend.tests.conftest import Desk, code

Presented = tuple[str, dict[str, str], dict[str, Any]]


@pytest.fixture
def presented(desk: Desk) -> Presented:
    """An open session, the holder's credential and a fresh challenge."""
    document = desk.document(desk.credential()["id"])
    session = desk.session()
    return session, document, desk.challenge(session)


def outcome(reply: Any) -> tuple[str, str]:
    assert reply.status_code == 201, reply.text
    return reply.json()["result"], reply.json()["reason"]


def decision_of(desk: Desk, session: str) -> Any:
    return desk.client.get(f"/verification-sessions/{session}").json()["decision"]


def test_holder_proof_is_accepted(desk: Desk, presented: Presented) -> None:
    session, document, challenge = presented
    reply = desk.decide(session, document, desk.prove(challenge, document))
    assert outcome(reply) == ("GRANT", "all_checks_passed")
    names = [*credential_checks.CHECKS, "holder_proof"]
    assert reply.json()["checks"] == dict.fromkeys(names, "passed") | dict.fromkeys(engine.OPTIONAL, "missing")
    assert reply.json()["policy_version"] == engine.load(Settings().policy_path).version
    assert decision_of(desk, session) == reply.json()


def test_repeated_reply_is_refused_and_logged(desk: Desk, presented: Presented) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document)
    first = desk.decide(session, document, proof)
    repeat = desk.decide(session, document, proof)
    assert (repeat.status_code, code(repeat)) == (409, "challenge_already_used")
    assert decision_of(desk, session) == first.json()
    refusals = [e["reason"] for e in desk.audit() if e["action"] == "challenge_refused"]
    assert refusals == ["challenge_already_used"]


def test_only_one_of_several_simultaneous_replies_succeeds(
    desk: Desk, presented: Presented
) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document)
    with ThreadPoolExecutor(max_workers=8) as pool:
        replies = list(pool.map(lambda _: desk.decide(session, document, proof), range(8)))
    assert sorted(r.status_code for r in replies) == [201] + [409] * 7
    actions = [e["action"] for e in desk.audit()]
    assert actions.count("challenge_consumed") == actions.count("decision_grant") == 1


def test_reply_cannot_be_repeated_in_another_session(desk: Desk, presented: Presented) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document)
    other = desk.session()
    reply = desk.decide(other, document, proof)
    assert (reply.status_code, code(reply)) == (404, "challenge_not_found")
    # Naming the other session's own challenge does not help: the signature is for the first.
    moved = {**proof, "challenge_id": desk.challenge(other)["id"]}
    assert outcome(desk.decide(other, document, moved)) == ("DENY", "holder_proof_invalid")
    assert outcome(desk.decide(session, document, proof))[1] == "all_checks_passed"


def test_another_persons_key_is_refused(desk: Desk, presented: Presented) -> None:
    session, document, challenge = presented
    reply = desk.decide(session, document, desk.prove(challenge, document, "thief"))
    assert outcome(reply) == ("DENY", "holder_proof_invalid")
    assert reply.json()["checks"]["holder_proof"] == "failed"
    # One attempt per request: the true holder cannot rescue a refused session.
    late = desk.decide(session, document, desk.prove(challenge, document))
    assert code(late) == "challenge_already_used"


@pytest.mark.parametrize(
    "changes",
    [
        {"format": "SHIELD-holder-proof-2"},
        {"session_id": f"ses_{'0' * 32}"},
        {"challenge_id": f"chl_{'0' * 32}"},
        {"nonce": "guess"},
        {"verifier_id": "library-desk"},
        {"purpose": "exam_hall"},
        {"credential_id": f"crd_{'0' * 32}"},
        {"credential_sha256": "0" * 64},
        {"extra": "field"},
    ],
    ids=lambda c: next(iter(c)),
)
def test_proof_covers_every_detail_of_the_request(
    desk: Desk, presented: Presented, changes: dict[str, str]
) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document, **changes)
    assert outcome(desk.decide(session, document, proof)) == ("DENY", "holder_proof_invalid")


def test_reply_to_one_verifier_is_no_use_to_another(desk: Desk, presented: Presented) -> None:
    _, document, _ = presented
    library = desk.session("library-desk")
    challenge = desk.challenge(library)
    assert challenge["verifier_id"] == "library-desk"
    for_records = desk.prove(challenge, document, verifier_id="records-desk-1")
    assert outcome(desk.decide(library, document, for_records))[1] == "holder_proof_invalid"

    library = desk.session("library-desk")
    proof = desk.prove(desk.challenge(library), document)
    assert outcome(desk.decide(library, document, proof))[1] == "all_checks_passed"


def test_signature_made_for_another_purpose_is_no_proof(
    desk: Desk, presented: Presented
) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document, context=b"SHIELD credential 1")
    assert outcome(desk.decide(session, document, proof))[1] == "holder_proof_invalid"


@pytest.mark.parametrize("signature", ["", "not base64!", "AAAA"])
def test_unreadable_signature_is_refused(
    desk: Desk, presented: Presented, signature: str
) -> None:
    session, document, challenge = presented
    proof = {"challenge_id": challenge["id"], "signature": signature}
    assert outcome(desk.decide(session, document, proof)) == ("DENY", "holder_proof_invalid")


def test_late_reply_is_refused_and_can_be_asked_for_again(
    desk: Desk, presented: Presented
) -> None:
    session, document, challenge = presented
    desk.clock.advance(seconds=60)
    late = desk.decide(session, document, desk.prove(challenge, document))
    assert (late.status_code, code(late)) == (409, "challenge_expired")
    assert decision_of(desk, session) is None
    fresh = desk.prove(desk.challenge(session), document)
    assert outcome(desk.decide(session, document, fresh))[1] == "all_checks_passed"


def test_new_challenge_replaces_the_unused_one(desk: Desk, presented: Presented) -> None:
    session, document, first = presented
    second = desk.challenge(session)
    assert first["nonce"] != second["nonce"]
    old = desk.decide(session, document, desk.prove(first, document))
    assert code(old) == "challenge_expired"
    assert desk.decide(session, document, desk.prove(second, document)).status_code == 201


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


@pytest.mark.parametrize(
    ("situation", "result", "reason"),
    [
        ("no reply", "REVIEW", "holder_proof_missing"),
        ("expired", "DENY", "credential_expired"),
        ("revoked", "DENY", "credential_revoked"),
        ("forged", "DENY", "signature_invalid"),
    ],
)
def test_nothing_is_granted_without_all_the_evidence(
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
    session = desk.session()
    # A good holder proof cannot make up for a bad credential.
    proof = None if situation == "no reply" else desk.prove(desk.challenge(session), document)
    decision = desk.decide(session, document, proof)
    assert outcome(decision) == (result, reason)
    assert decision.json()["checks"]["holder_proof"] == (
        "missing" if situation == "no reply" else "not_reached"
    )
    # A forged document must not be recorded against the real credential.
    assert decision.json()["credential_id"] == (None if situation == "forged" else credential_id)


def test_check_that_never_ran_is_not_counted_as_passed(
    desk: Desk, presented: Presented, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fault that skips the holder check must not lead to a grant."""
    session, document, challenge = presented
    faulty = credential_checks.CredentialCheck(None, credential_checks.CHECKS, None)
    monkeypatch.setattr(credential_checks, "check", lambda *_: faulty)
    decision = desk.decide(session, document, desk.prove(challenge, document))
    assert outcome(decision) == ("REVIEW", "holder_proof_missing")
    assert decision.json()["checks"]["holder_proof"] == "not_reached"


def test_audit_log_holds_only_codes_and_random_identifiers(
    desk: Desk, presented: Presented
) -> None:
    session, document, challenge = presented
    proof = desk.prove(challenge, document)
    desk.decide(session, document, proof)
    log = str(desk.audit())
    for private in (challenge["nonce"], proof["signature"], "DEMO-T001", "Test Person", "records-desk-1"):
        assert private not in log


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
