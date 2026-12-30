"""Run every scenario through the real SHIELD service and record what it does.

A temporary service is started on this computer with made-up students and real
signatures. The simulator then uses these decisions and times instead of guesses.
Writes service_results.json.
"""

import base64
import hashlib
import json
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.config import Settings  # noqa: E402
from backend.database.engine import Database  # noqa: E402
from backend.database.migrate import migrate  # noqa: E402
from backend.main import create_app  # noqa: E402
from backend.routes.dependencies import current_time  # noqa: E402
from backend.services import issuer_auth, issuer_key  # noqa: E402
from research.simulation.scenarios import SCENARIOS  # noqa: E402

HERE = Path(__file__).parent
FACES = ROOT / "research" / "face_comparison" / "data"
MODELS = ROOT / "backend" / ".data" / "models"
PASSWORD = "temporary measuring password"
REPEATS = 40
SIGN_IN_NODE = """
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
const { secretKey } = ml_dsa65.keygen(); const times = []
for (let i = 0; i < 260; i++) {
  const message = crypto.getRandomValues(new Uint8Array(600)); const start = performance.now()
  ml_dsa65.sign(message, secretKey); if (i >= 60) times.push(performance.now() - start)
}
console.log(JSON.stringify(times))
"""


def b64(value: bytes) -> str:
    return base64.b64encode(value).decode()


class Desk:
    """A small client that times each request it sends."""

    def __init__(self, client: httpx.Client, clock: list[timedelta]) -> None:
        self.client, self.clock = client, clock
        self.times: dict[str, list[float]] = defaultdict(list)
        self.count = 0
        self.sign_in()

    def sign_in(self) -> None:
        token = self.send("sign_in", "POST", "/issuer/session", {"password": PASSWORD})["token"]
        self.client.headers["Authorization"] = f"Bearer {token}"
        self.signed_in_at = self.clock[0]

    def send(self, name: str, method: str, path: str, body: Any = None) -> Any:
        start = time.perf_counter()
        reply = self.client.request(method, path, json=body)
        self.times[name].append((time.perf_counter() - start) * 1000)
        return reply.json() if reply.content else None

    def student(self, days: float = 30) -> tuple[str, str, MLDSA65PrivateKey, dict[str, str]]:
        if self.clock[0] - self.signed_in_at > timedelta(minutes=20):
            self.sign_in()  # the clock was moved on, so the sign-in is running out
        self.count += 1
        key = MLDSA65PrivateKey.generate()
        student = self.send(
            "register", "POST", "/students",
            {"reference": f"DEMO-M{self.count:05d}", "display_name": "Made Up"},
        )["id"]
        public = b64(key.public_key().public_bytes_raw())
        key_id = self.send(
            "register_key", "POST", f"/students/{student}/keys",
            {"algorithm": "ML-DSA-65", "public_key": public},
        )["id"]
        expires = datetime.now(UTC) + self.clock[0] + timedelta(days=days)
        credential = self.send(
            "issue", "POST", f"/students/{student}/credentials",
            {"key_id": key_id, "expires_at": expires.isoformat()},
        )["id"]
        document = self.send("document", "GET", f"/credentials/{credential}/document")
        return student, credential, key, document

    def ask(self) -> dict[str, Any]:
        session = self.send(
            "start_session", "POST", "/verification-sessions", {"verifier_id": "records-desk-1"}
        )["id"]
        return self.send("challenge", "POST", f"/verification-sessions/{session}/challenges")

    @staticmethod
    def sign(challenge: dict[str, Any], document: dict[str, str], key: MLDSA65PrivateKey) -> dict:
        fields = {
            "format": "SHIELD-holder-proof-1",
            "session_id": challenge["session_id"],
            "challenge_id": challenge["id"],
            "nonce": challenge["nonce"],
            "verifier_id": challenge["verifier_id"],
            "purpose": challenge["purpose"],
            "credential_id": json.loads(document["payload"])["credential_id"],
            "credential_sha256": hashlib.sha256(document["payload"].encode()).hexdigest(),
        }
        text = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
        signature = key.sign(text, b"SHIELD holder proof 1")
        return {"challenge_id": challenge["id"], "signature": b64(signature)}

    def decide(
        self, challenge: dict, document: dict, proof: dict | None, photo: str | None = None
    ) -> dict[str, Any]:
        return self.send(
            "decision_with_photo" if photo else "decision", "POST",
            f"/verification-sessions/{challenge['session_id']}/decision",
            {"credential": document, "holder_proof": proof, "face_photo": photo},
        )


def play(desk: Desk, scenario: str) -> dict[str, Any]:
    """Act out one scenario against the real service and return its decision."""
    student, credential, key, document = desk.student(1 if scenario == "expired_credential" else 30)
    if scenario == "expired_credential":
        desk.clock[0] += timedelta(days=2)
    if scenario == "outdated_reference":
        desk.send(
            "correct", "PUT", f"/students/{student}/reference",
            {"reference": f"DEMO-C{desk.count:05d}"},
        )
    if scenario == "revoked_credential":
        desk.send(
            "revoke", "POST", f"/credentials/{credential}/revocation", {"reason": "key_compromised"}
        )
    if scenario == "forged_credential":
        changed = document["payload"].replace('"version":1', '"version":2')
        document = {**document, "payload": changed}
    if scenario == "copied_credential":
        key = MLDSA65PrivateKey.generate()

    old = desk.sign(desk.ask(), document, key) if scenario == "replayed_reply" else None
    challenge = desk.ask()
    if scenario == "slow_reply":
        late = desk.sign(challenge, document, key)
        desk.clock[0] += timedelta(seconds=61)
        refused = desk.decide(challenge, document, late)
        assert refused["error"]["code"] == "challenge_expired", refused
        challenge = desk.send(
            "challenge", "POST", f"/verification-sessions/{challenge['session_id']}/challenges"
        )
    proof = None if scenario == "no_reply" else desk.sign(challenge, document, key)
    if old is not None:
        proof = {"challenge_id": challenge["id"], "signature": old["signature"]}
    return desk.decide(challenge, document, proof)


def time_faces(desk: Desk) -> None:
    """Enrol a rendered person and compare another picture of them."""
    enrol, compare = (b64((FACES / "4" / name).read_bytes()) for name in ("27.png", "18.png"))
    student, _, key, document = desk.student()
    desk.send("enrol_face", "PUT", f"/students/{student}/face", {"consent": True, "photo": enrol})
    for _ in range(REPEATS + 1):
        challenge = desk.ask()
        reply = desk.decide(challenge, document, desk.sign(challenge, document, key), compare)
        assert reply["face_result"] == "match", reply
    del desk.times["decision_with_photo"][0]  # the first one loads the models


def summary(values: list[float]) -> dict[str, float | list[float]]:
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "median_ms": round(ordered[len(ordered) // 2], 3),
        "p95_ms": round(ordered[int(len(ordered) * 0.95)], 3),
        # 0th, 5th, ... 100th percentile, for the simulator to draw from
        "every_5th_percentile_ms": [
            round(ordered[min(len(ordered) - 1, len(ordered) * p // 100)], 3)
            for p in range(0, 101, 5)
        ],
    }


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(database_path=Path(folder) / "register.db")
        signer = issuer_key.create()
        issuer_key.save(settings.issuer_key_path, signer, PASSWORD)
        issuer_key.install_trusted_key(settings.trusted_issuer_path, signer.key.public_key())
        settings.face_models_path.symlink_to(MODELS)
        migrate(settings.database_path)
        database = Database(settings.database_path)
        with database.writing() as session:
            issuer_auth.set_password(session, PASSWORD)
        database.engine.dispose()

        clock = [timedelta()]
        app = create_app(settings)
        app.dependency_overrides[current_time] = lambda: datetime.now(UTC) + clock[0]
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
        )
        thread = threading.Thread(target=server.run)
        thread.start()
        try:
            while not server.started:
                time.sleep(0.02)
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30) as client:
                desk = Desk(client, clock)
                outcomes = {}
                for scenario in SCENARIOS:
                    seen = set()
                    for _ in range(REPEATS):
                        reply = play(desk, scenario.name)
                        seen.add(
                            json.dumps(
                                {key: reply[key] for key in ("result", "reason", "checks")},
                                sort_keys=True,
                            )
                        )
                    if len(seen) != 1:
                        raise SystemExit(f"{scenario.name} gave different results: {seen}")
                    outcomes[scenario.name] = json.loads(seen.pop())
                time_faces(desk)
                policy = client.get("/health").json()["version"]
        finally:
            server.should_exit = True
            thread.join()

    signing = json.loads(
        subprocess.run(
            ["node", "--input-type=module", "-e", SIGN_IN_NODE],
            cwd=ROOT, capture_output=True, text=True, check=True, timeout=60,
        ).stdout
    )
    wanted = ("start_session", "challenge", "decision", "decision_with_photo")
    results = {
        "runs_per_scenario": REPEATS,
        "service_version": policy,
        "policy_version": app.state.policy.version,
        "outcomes": outcomes,
        "milliseconds": {
            **{name: summary(desk.times[name]) for name in wanted},
            "wallet_signing_in_node": summary(signing),
        },
        "environment": {"machine": platform.machine(), "python": platform.python_version()},
    }
    (HERE / "service_results.json").write_text(json.dumps(results, indent=1) + "\n")
    for name, outcome in outcomes.items():
        print(f"{name:20} {outcome['result']:7} {outcome['reason']}")
    print(json.dumps(results["milliseconds"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
