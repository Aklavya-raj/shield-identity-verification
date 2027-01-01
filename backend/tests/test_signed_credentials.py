"""Phase 3 checkpoint: a valid credential passes; altered, expired, revoked and
wrongly signed ones fail."""

import base64
import json
import sqlite3
import stat
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from backend import manage
from backend.config import Settings
from backend.services import credential_checks, issuer_key, signatures
from backend.services.credential_format import Claims, SignedDocument, decode, encode
from backend.services.issuer_key import IssuerSigner
from backend.tests.conftest import PASSWORD, Clock, Desk, code, running_service, sign_in


@pytest.fixture
def presented(desk: Desk) -> dict[str, str]:
    return desk.document(desk.credential()["id"])


def as_json(document: SignedDocument) -> dict[str, str]:
    signature = base64.b64encode(document.signature).decode()
    return {"payload": document.payload, "signature": signature}


def refusal(desk: Desk, document: dict[str, str]) -> str:
    result = desk.check(document)
    assert result["valid"] is False
    assert not all(item["passed"] for item in result["checks"])
    return result["reason"]


def test_valid_credential_passes_every_check(desk: Desk, presented: dict[str, str]) -> None:
    result = desk.check(presented)
    assert (result["valid"], result["reason"]) == (True, None)
    assert [item["name"] for item in result["checks"]] == list(credential_checks.CHECKS)
    assert all(item["passed"] for item in result["checks"])


def test_signed_fields_are_the_documented_ones(desk: Desk, presented: dict[str, str]) -> None:
    fields = json.loads(presented["payload"])
    assert set(fields) == {
        "format",
        "credential_id",
        "version",
        "reference",
        "holder_public_key",
        "issuer_id",
        "issued_at",
        "expires_at",
    }
    assert "Test Person" not in presented["payload"]


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("credential_id", f"crd_{'0' * 32}", "signature_invalid"),
        ("version", 2, "signature_invalid"),
        ("reference", "DEMO-T999", "signature_invalid"),
        ("holder_public_key", base64.b64encode(b"\1" * 1952).decode(), "signature_invalid"),
        ("issued_at", "2026-01-01T00:00:00Z", "signature_invalid"),
        ("expires_at", "2031-01-01T00:00:00Z", "signature_invalid"),
        ("issuer_id", f"iss_{'0' * 32}", "issuer_not_trusted"),
        ("format", "SHIELD-credential-2", "credential_malformed"),
    ],
)
def test_changing_any_signed_field_is_refused(
    desk: Desk, presented: dict[str, str], field: str, value: object, reason: str
) -> None:
    fields = {**json.loads(presented["payload"]), field: value}
    payload = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    assert payload != presented["payload"]
    assert refusal(desk, {**presented, "payload": payload}) == reason


@pytest.mark.parametrize(
    "change",
    [
        lambda s: bytes([s[0] ^ 1]) + s[1:],
        lambda s: s[:-1] + bytes([s[-1] ^ 1]),
        lambda s: s[:-1],
        lambda s: s + b"\0",
        lambda s: b"",
    ],
)
def test_changed_signature_is_refused(
    desk: Desk, presented: dict[str, str], change: Callable[[bytes], bytes]
) -> None:
    changed = base64.b64encode(change(base64.b64decode(presented["signature"]))).decode()
    assert refusal(desk, {**presented, "signature": changed}) == "signature_invalid"
    assert refusal(desk, {**presented, "signature": "not base64!"}) == "signature_invalid"


def test_another_issuers_signature_is_refused(desk: Desk, presented: dict[str, str]) -> None:
    impostor = issuer_key.create()
    claims = decode(presented["payload"])
    honest_name = impostor.sign(replace(claims, issuer_id=impostor.issuer_id))
    assert refusal(desk, as_json(honest_name)) == "issuer_not_trusted"
    # Claiming to be the trusted issuer does not help.
    assert refusal(desk, as_json(impostor.sign(claims))) == "signature_invalid"


def test_revoked_and_expired_credentials_are_refused(desk: Desk) -> None:
    credential = desk.credential(hours=1)
    document = desk.document(credential["id"])
    desk.clock.advance(minutes=59, seconds=59)
    assert desk.check(document)["valid"]
    desk.clock.advance(seconds=1)
    assert refusal(desk, document) == "credential_expired"

    desk.headers = sign_in(desk.client)  # the earlier sign-in ended after 30 minutes
    replacement = desk.issue(credential["student_id"], credential["key_id"], hours=1).json()
    document = desk.document(replacement["id"])
    assert desk.check(document)["valid"]
    desk.revoke(replacement["id"])
    assert refusal(desk, document) == "credential_revoked"


def test_signature_made_for_another_purpose_is_refused(
    desk: Desk, presented: dict[str, str], signer: IssuerSigner
) -> None:
    for context in (b"", b"SHIELD holder proof 1"):
        payload = presented["payload"]
        other = SignedDocument(payload, signatures.sign(signer.key, payload.encode(), context))
        assert refusal(desk, as_json(other)) == "signature_invalid"


@pytest.mark.parametrize(
    "respell",
    [
        lambda p: p + " ",
        lambda p: p.replace('"version":1', '"version": 1'),
        lambda p: p.replace('"version":1', '"version":1,"version":1'),
        lambda p: p.replace('"version":1', '"version":true'),
        lambda p: p.replace('"version":1', '"version":1,"zzz":1'),
        lambda p: p.replace("DEMO", "\\u0044EMO"),
        lambda p: json.dumps(dict(reversed(json.loads(p).items())), separators=(",", ":")),
        lambda p: "[]",
        lambda p: "[" * 5000,
        lambda p: "",
    ],
)
def test_only_one_spelling_is_accepted_even_if_signed(
    desk: Desk, presented: dict[str, str], signer: IssuerSigner, respell: Callable[[str], str]
) -> None:
    payload = respell(presented["payload"])
    assert payload != presented["payload"]
    signature = signatures.sign(signer.key, payload.encode(), signatures.CREDENTIAL_CONTEXT)
    document = as_json(SignedDocument(payload, signature))
    assert refusal(desk, document) == "credential_malformed"


def test_signed_credential_must_match_the_register(
    desk: Desk, settings: Settings, signer: IssuerSigner
) -> None:
    credential = desk.credential()
    document = desk.document(credential["id"])
    unknown = replace(decode(document["payload"]), credential_id=f"crd_{'0' * 32}")
    assert refusal(desk, as_json(signer.sign(unknown))) == "credential_unknown"

    connection = sqlite3.connect(settings.database_path)
    connection.execute("UPDATE credentials SET expires_at = '2031-01-01 00:00:00.000000'")
    connection.commit()
    connection.close()
    assert refusal(desk, document) == "register_mismatch"


def test_correcting_a_reference_needs_a_replacement_credential(desk: Desk) -> None:
    credential = desk.credential()
    old = desk.document(credential["id"])
    desk.client.put(
        f"/students/{credential['student_id']}/reference",
        json={"reference": "DEMO-NEW1"},
        headers=desk.headers,
    )
    assert desk.state(credential["id"]) == "active"
    assert refusal(desk, old) == "reference_out_of_date"
    desk.revoke(credential["id"], "replaced")
    replacement = desk.issue(credential["student_id"], credential["key_id"]).json()
    assert desk.check(desk.document(replacement["id"]))["valid"]
    assert refusal(desk, old) == "credential_revoked"


def test_unsigned_record_from_phase_2_has_no_document(desk: Desk, settings: Settings) -> None:
    credential = desk.credential()
    connection = sqlite3.connect(settings.database_path)
    connection.execute("UPDATE credentials SET signed_payload = NULL, signature = NULL")
    connection.commit()
    connection.close()
    reply = desk.client.get(f"/credentials/{credential['id']}/document", headers=desk.headers)
    assert (reply.status_code, code(reply)) == (409, "credential_not_signed")


def test_encoding_is_repeatable_and_uses_whole_utc_seconds() -> None:
    at = datetime(2027, 1, 4, 9, 0, 0, 999_999, tzinfo=UTC)
    claims = Claims("crd_1", 1, "DEMO-0001", b"key", "iss_1", at, at + timedelta(days=1))
    assert encode(claims) == encode(claims)
    assert '"issued_at":"2027-01-04T09:00:00Z"' in encode(claims)
    assert decode(encode(claims)).issued_at == at.replace(microsecond=0)


# Keys


def test_private_key_is_encrypted_and_never_leaves(
    desk: Desk, settings: Settings, signer: IssuerSigner
) -> None:
    credential = desk.credential()
    seed = signer.key.private_bytes_raw()
    connection = sqlite3.connect(settings.database_path)
    dump = "\n".join(connection.iterdump())
    connection.close()
    shown = json.dumps([credential, desk.document(credential["id"]), desk.audit()])
    stored = settings.issuer_key_path.read_text() + settings.trusted_issuer_path.read_text()
    for spelling in (seed.hex(), seed.hex().upper(), base64.b64encode(seed).decode()):
        assert spelling not in dump + shown + stored
    assert stat.S_IMODE(settings.issuer_key_path.stat().st_mode) == 0o600
    assert issuer_key.unlock(settings.issuer_key_path, "wrong password here") is None


def test_without_a_signing_key_nothing_is_issued(settings: Settings, clock: Clock) -> None:
    settings.issuer_key_path.unlink()
    with running_service(settings, clock) as client:
        desk = Desk(client, sign_in(client), clock)
        student = desk.student()
        reply = desk.issue(student["id"], desk.key(student["id"])["id"])
        assert (reply.status_code, code(reply)) == (503, "issuer_key_missing")
        url = f"/students/{student['id']}/credentials"
        assert client.get(url, headers=desk.headers).json() == []


def test_without_a_trusted_key_nothing_is_accepted(
    desk: Desk, settings: Settings, presented: dict[str, str]
) -> None:
    session = desk.session()
    for content in (None, b"", b"-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----\n"):
        settings.trusted_issuer_path.unlink(missing_ok=True)
        if content is not None:
            settings.trusted_issuer_path.write_bytes(content)
        for reply in (
            desk.client.post("/credentials/check", json=presented),
            desk.decide(session, presented),
        ):
            assert (reply.status_code, code(reply)) == (503, "trusted_issuer_missing")


def answer_prompts(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    remaining = iter(answers)
    monkeypatch.setattr(manage.getpass, "getpass", lambda _: next(remaining))


def test_changing_the_password_keeps_the_signing_key(
    settings: Settings, signer: IssuerSigner, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = manage.Database(settings.database_path)
    trusted = settings.trusted_issuer_path.read_bytes()
    answer_prompts(monkeypatch, "not the password")
    assert manage.set_issuer_password(database, settings) == 1
    answer_prompts(monkeypatch, PASSWORD, "a new long password", "a new long password")
    assert manage.set_issuer_password(database, settings) == 0
    database.engine.dispose()

    assert issuer_key.unlock(settings.issuer_key_path, PASSWORD) is None
    changed = issuer_key.unlock(settings.issuer_key_path, "a new long password")
    assert changed is not None and changed.issuer_id == signer.issuer_id
    assert settings.trusted_issuer_path.read_bytes() == trusted


def test_a_lost_signing_key_is_replaced_only_on_request(
    settings: Settings, signer: IssuerSigner, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    database = manage.Database(settings.database_path)
    trusted = settings.trusted_issuer_path.read_bytes()
    settings.issuer_key_path.unlink()
    answer_prompts(monkeypatch)  # refused before any question
    assert manage.set_issuer_password(database, settings) == 1
    assert "--replace-issuer-key" in capsys.readouterr().out
    assert settings.trusted_issuer_path.read_bytes() == trusted
    assert not settings.issuer_key_path.exists()

    answer_prompts(monkeypatch, "a new long password", "a new long password")
    assert manage.set_issuer_password(database, settings, replace_issuer_key=True) == 0
    database.engine.dispose()
    new = issuer_key.unlock(settings.issuer_key_path, "a new long password")
    assert new is not None and new.issuer_id != signer.issuer_id
    assert issuer_key.trusted_key(settings.trusted_issuer_path) == new.key.public_key()


def test_losing_both_key_files_does_not_replace_the_issuer_silently(
    desk: Desk, settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The register still holds credentials that a new key would make invalid."""
    desk.credential()
    settings.issuer_key_path.unlink()
    settings.trusted_issuer_path.unlink()
    database = manage.Database(settings.database_path)
    answer_prompts(monkeypatch)  # refused before any question
    assert manage.set_issuer_password(database, settings) == 1
    database.engine.dispose()
    assert "--replace-issuer-key" in capsys.readouterr().out
    assert not settings.trusted_issuer_path.exists()


def test_a_failed_key_installation_can_be_repeated(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stopped half way: no trusted key without its private half, and the password is unchanged."""
    settings.issuer_key_path.unlink(missing_ok=True)
    settings.trusted_issuer_path.unlink(missing_ok=True)
    database = manage.Database(settings.database_path)

    def full_disk(*_: object) -> None:
        raise OSError("No space left on device")

    with monkeypatch.context() as broken:
        broken.setattr(issuer_key, "install_trusted_key", full_disk)
        answer_prompts(broken, "a new long password", "a new long password")
        with pytest.raises(OSError):
            manage.set_issuer_password(database, settings)
    assert not settings.trusted_issuer_path.exists()

    answer_prompts(monkeypatch, *["a new long password"] * 3)
    assert manage.set_issuer_password(database, settings) == 0
    database.engine.dispose()
    signer = issuer_key.unlock(settings.issuer_key_path, "a new long password")
    assert signer is not None
    assert issuer_key.trusted_key(settings.trusted_issuer_path) == signer.key.public_key()


def test_signing_key_is_forgotten_when_the_sign_in_ends(desk: Desk) -> None:
    sessions = desk.client.app.state.issuer_sessions  # type: ignore[attr-defined]
    token = desk.headers["Authorization"].removeprefix("Bearer ")
    assert sessions.signer(token) is not None
    desk.clock.advance(minutes=30)
    assert desk.client.get("/students", headers=desk.headers).status_code == 401
    assert sessions.signer(token) is None
