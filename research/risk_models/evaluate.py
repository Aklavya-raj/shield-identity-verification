"""The final evaluation, on people no model has seen.

    backend/.venv/bin/python -m research.risk_models.evaluate

Checks the frozen protocol, writes down that the test people are being opened, and only then
reads their labels. An interrupted run therefore stays visible in openings.json. If the test
people were already opened for another protocol, a reason must be given with --again.
Writes frozen/test.csv, real_logins.json and the report.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from research.risk_models import data, inference, measures, report

OPENINGS = report.OUTPUT / "openings.json"


def allowed(history: list[dict[str, Any]], protocol: str, reason: str | None) -> str:
    """The reason to write down, or a refusal."""
    if not history:
        return reason or "first use"
    if history[-1]["protocol_sha256"] == protocol:
        return reason or "same protocol again"
    if not reason:
        raise SystemExit(
            "The test people were already opened for another protocol. Give a reason with --again."
        )
    return reason


def open_test(path: Path, protocol: str, reason: str | None) -> list[dict[str, Any]]:
    history = json.loads(path.read_text()) if path.exists() else []
    entry = {
        "opened": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol_sha256": protocol,
        "reason": allowed(history, protocol, reason),
        "status": "opened",
    }
    write(path, [*history, entry])
    return [*history, entry]


def write(path: Path, content: Any) -> None:
    path.write_text(json.dumps(content, indent=1) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the frozen models on the test people.")
    parser.add_argument("--again", metavar="REASON", help="open the test people for another protocol")
    arguments = parser.parse_args()
    protocol = inference.verify()
    history = open_test(OPENINGS, inference.fingerprint(), arguments.again)

    rows = data.load_rows("test")
    people = {row["subject_id"] for row in rows}
    for split in ("train", "validation"):
        if people & {row["subject_id"] for row in data.load_rows(split)}:
            raise SystemExit(f"A test person is also in the {split} group.")
    data.freeze(rows, data.FROZEN / "test.csv")

    logins = data.load_real_logins()
    sessions = data.to_sessions(logins, data.INPUT_SETS["context"])
    scored = report.score_all(protocol, "context", sessions, calibrated=False)
    write(
        report.OUTPUT / "real_logins.json",
        {
            "note": "Group B of the public login data, return visits. Not desk visits, and not simulated.",
            "users": len(set(sessions.subject.tolist())),
            "models": measures.measure(scored, sessions),
        },
    )
    history[-1] |= {
        "status": "completed",
        "eligible": data.count_eligible("test"),
        "people_sha256": data.digest(people),
        "sessions_sha256": data.digest(row["session_id"] for row in rows),
    }
    write(OPENINGS, history)
    return report.main([])


if __name__ == "__main__":
    sys.exit(main())
