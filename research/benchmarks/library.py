"""Time single operations of the service's own code, without HTTP.

Started by run.py, in a new process for each run. Reads a JSON job, prints one row per trial.
"""

import base64
import json
import os
import random
import sys
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey

from backend.advice import ranking
from backend.biometrics.face import FaceReader, similarity
from backend.config import DEFAULT_DATABASE, Settings
from backend.database.engine import Database
from backend.database.models import Challenge, VerificationSession
from backend.policy import engine
from backend.policy.engine import REQUIRED
from backend.services import credential_checks, holder_proof, issuer_key, signatures
from backend.services.credential_format import SignedDocument, decode
from research.benchmarks.service import PASSWORD
from research.key_establishment import channel

Work = Callable[[], object]
# What to time, and how to tell that its answer is right.
Operation = tuple[str, int, Work, Callable[[object], bool]]


def operations(job: dict, settings: Settings) -> Iterator[Operation]:
    now = datetime.now(UTC)
    signer = issuer_key.unlock(settings.issuer_key_path, PASSWORD)
    assert signer is not None
    trusted = issuer_key.trusted_key(settings.trusted_issuer_path)
    document = SignedDocument(job["credential"]["payload"], base64.b64decode(job["credential"]["signature"]))
    claims = decode(document.payload)

    yield "credential_signing", 0, lambda: signer.sign(claims), lambda d: d.payload == document.payload
    yield (
        "credential_signature_check", 0,
        lambda: signatures.is_valid(
            trusted, document.signature, document.payload.encode(), signatures.CREDENTIAL_CONTEXT
        ),
        lambda valid: valid is True,
    )
    database = Database(settings.database_path)

    def full_check() -> bool:
        with database.reading() as session:
            return credential_checks.check(session, now, trusted, document).valid

    yield "credential_full_check", 0, full_check, lambda valid: valid is True

    wallet = MLDSA65PrivateKey.generate()
    public = wallet.public_key().public_bytes_raw()
    item = VerificationSession(id="ses_0", verifier_id="records-desk-1", purpose="records_desk")
    challenge = Challenge(id="chl_0", nonce="n" * 43, expires_at=now + timedelta(minutes=1))
    text = holder_proof.message(item, challenge, claims.credential_id, document.payload)
    reply = wallet.sign(text.encode(), signatures.HOLDER_CONTEXT)
    yield (
        "holder_verification", 0,
        lambda: holder_proof.is_valid(
            public, reply, holder_proof.message(item, challenge, claims.credential_id, document.payload)
        ),
        lambda valid: valid is True,
    )

    for size in job["message_sizes"]:
        recipient, message = MLKEM768PrivateKey.generate(), os.urandom(size)
        address = recipient.public_key().public_bytes_raw()
        sealed = channel.seal(address, message)
        yield "key_seal_python", size, lambda a=address, m=message: channel.seal(a, m), lambda s: len(s.nonce) == 12
        yield (
            "key_open_python", size, lambda r=recipient, s=sealed: channel.open_sealed(r, s),
            lambda opened, m=message: opened == m,
        )

    policy = engine.load(settings.policy_path)
    evidence = dict.fromkeys(REQUIRED, "passed")
    yield "policy_evaluation", 0, lambda: policy.machine.run(evidence), lambda d: d.result == "GRANT"
    estimates = ranking.load()
    yield (
        "check_ranking", 0,
        lambda: ranking.advise(policy, evidence, ranking.Visit(), estimates, "information_gain"),
        lambda advice: advice.recommended is not None,
    )

    from research.risk_models import data, inference  # late: it loads XGBoost

    protocol = inference.verify()
    rows = data.read_frozen("validation")[:1]
    inputs = data.INPUT_SETS["context"]
    for name in inference.MODELS:
        pipeline = inference.load(protocol, name, "context")
        yield (
            f"risk_{name}", 0,
            lambda p=pipeline: p.probability(p.score(data.to_features(rows, inputs))),
            lambda answer: 0 < answer[0] < 1,
        )

    if job["photos"]:
        reader = FaceReader(DEFAULT_DATABASE.parent / "models")
        enrolled = reader.read(job["photos"]["enrol"]).embedding
        for side, picture in job["photos"]["compare"]:
            yield (
                "face_reading", side, lambda p=picture: reader.read(p),
                lambda reading: reading.embedding is not None and similarity(enrolled, reading.embedding) > 0.5,
            )
        blob = np.random.default_rng(0).uniform(0, 255, (1, 3, 112, 112)).astype(np.float32)
        name = reader._embedder.get_inputs()[0].name
        yield (
            "face_embedding_only", 112, lambda: reader._embedder.run(None, {name: blob}),
            lambda out: out[0].shape == (1, 128),
        )


def prove_policy(settings: Settings) -> Operation:
    """Done once, when the service starts."""
    text = settings.policy_path.read_text()

    def prove() -> bool:
        engine.check.cache_clear()
        return engine.check(text).proved

    return "policy_proof_at_start", 0, prove, lambda proved: proved is True


def main() -> int:
    cv2.setNumThreads(2)  # the same as the service's two face threads
    job = json.loads(sys.stdin.read())
    if job["photos"]:
        job["photos"] = {
            "enrol": base64.b64decode(job["photos"]["enrol"]),
            "compare": [(p["side"], base64.b64decode(p["picture"])) for p in job["photos"]["compare"]],
        }
    settings = Settings(database_path=Path(job["database"]))
    todo = [
        (operation, job["photo_warm_up"], job["photo_trials"])
        if operation[0] == "face_reading"
        else (operation, job["warm_up"], job["trials"])
        for operation in operations(job, settings)
    ]
    todo.append((prove_policy(settings), 1, 3))
    random.Random(job["run"]).shuffle(todo)  # so that no operation always runs last
    for (name, size, work, right), warm_up, trials in todo:
        rows = []
        for trial in range(warm_up + trials):
            start = time.perf_counter_ns()
            answer = work()
            took = (time.perf_counter_ns() - start) / 1e6
            rows.append({
                "operation": name, "size": size, "trial": trial, "warm_up": trial < warm_up,
                "ms": took, "ok": bool(right(answer)),
            })
        print("\n".join(map(json.dumps, rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
