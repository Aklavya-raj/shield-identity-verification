"""Play every kind of visit through the real SHIELD service, and compare with the offline player.

    backend/.venv/bin/python -m research.experiments.live   # about 15 seconds

A temporary service, made-up students, real signatures and rendered faces. The staff member
follows the service's suggestion each time. Writes research/results/experiments/live.csv.
"""

import base64
import csv
import itertools
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from typing import Any

import cv2
import httpx
import numpy as np

from backend.advice import ranking
from backend.advice.ranking import STRATEGIES
from research.benchmarks.run import FACES, ROOT
from research.benchmarks.service import PASSWORD
from research.experiments.compare import RESULTS
from research.experiments.play import Player, Setup
from research.simulation import measure_service

VISITS: tuple[dict[str, str], ...] = (
    {"first_visit": "1", "new_network": "0", "new_country": "0"},
    *({"first_visit": "0", "new_network": n, "new_country": c} for n in "01" for c in "01"),
)
OUTCOMES = ("passed", "failed", "missing")
CARD = {"passed": "matches", "failed": "differs", "missing": None}
# The ones that need no change of clock.
REFUSED = ("copied_credential", "replayed_reply", "forged_credential", "revoked_credential", "outdated_reference", "no_reply")
FIELDS = ("strategy", "scenario", "first_visit", "new_network", "new_country", "face_match", "staff_card_check",
          "offline_result", "offline_asked", "live_result", "live_asked", "same", "advice_ms")


def pictures() -> dict[str, str]:
    files = {"enrol": FACES / "27.png", "passed": FACES / "18.png", "failed": FACES.parent / "5" / "9.png"}
    found = {name: base64.b64encode(path.read_bytes()).decode() for name, path in files.items()}
    return found | {"missing": base64.b64encode(cv2.imencode(".png", np.full((112, 112, 3), 128, np.uint8))[1].tobytes()).decode()}


def follow_advice(desk: Any, session: str, document: dict, strategy: str, case: dict[str, str]) -> tuple[list[str], float]:
    """Do what is suggested until nothing is. If there is no card to look at, take the next check."""
    asked: list[str] = []
    spent = 0.0
    while True:
        visit = {} if case["first_visit"] == "1" else {k: case[k] == "1" for k in ("new_network", "new_country")}
        body = {
            "credential": document, "strategy": strategy, "visit": visit, "photo_taken": "face_match" in asked,
            "staff_card": CARD[case["staff_card_check"]] if "staff_card_check" in asked else None,
        }
        start = time.perf_counter()
        advice = desk.send("advice", "POST", f"/verification-sessions/{session}/advice", body)
        spent += (time.perf_counter() - start) * 1000
        left = [item["check"] for item in advice["ranking"] if item["check"] not in asked]
        if advice["recommended"] is None or not left:
            return asked, spent
        asked.append(left[0])


def main() -> int:
    estimates = ranking.load()
    assert estimates is not None
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        service = subprocess.Popen(
            [sys.executable, "-m", "research.benchmarks.service", folder],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
        assert service.stdin is not None and service.stdout is not None
        try:
            base = f"http://127.0.0.1:{int(service.stdout.readline())}"
            measure_service.PASSWORD = PASSWORD
            with httpx.Client(base_url=base, timeout=30) as client:
                desk = measure_service.Desk(client, [timedelta()])
                photo = pictures()
                student, _, key, document = desk.student()
                desk.send("enrol_face", "PUT", f"/students/{student}/face", {"consent": True, "photo": photo["enrol"]})
                for strategy in STRATEGIES:
                    player = Player(Setup(strategy, estimates.ask_from), estimates)
                    for visit, face, card in itertools.product(VISITS, OUTCOMES, OUTCOMES):
                        case = visit | {"session_id": "-", "scenario": "normal", "face_match": face, "staff_card_check": card, "registered_phone_code": "missing"}
                        offline = player.play(case)
                        challenge = desk.ask()
                        asked, spent = follow_advice(desk, challenge["session_id"], document, strategy, case)
                        decision = desk.send(
                            "decision", "POST", f"/verification-sessions/{challenge['session_id']}/decision",
                            {
                                "credential": document, "holder_proof": desk.sign(challenge, document, key),
                                "face_photo": photo[face] if "face_match" in asked else None,
                                "staff_card": CARD[card] if "staff_card_check" in asked else None,
                            },
                        )
                        rows.append({
                            "strategy": strategy, **{k: case[k] for k in FIELDS[1:7]},
                            "offline_result": offline.result, "offline_asked": "+".join(offline.asked),
                            "live_result": decision["result"], "live_asked": "+".join(asked),
                            "same": int((offline.result, offline.asked) == (decision["result"], tuple(asked))),
                            "advice_ms": round(spent, 2),
                        })
                for scenario in REFUSED:
                    offline = Player(Setup("information_gain", 0.0), estimates).play(
                        VISITS[0] | {"session_id": "-", "scenario": scenario, "face_match": "passed", "staff_card_check": "passed", "registered_phone_code": "missing"}
                    )
                    decision = measure_service.play(desk, scenario)
                    rows.append({
                        "strategy": "any", "scenario": scenario, "offline_result": offline.result,
                        "live_result": decision["result"], "same": int(offline.result == decision["result"]),
                    })
        finally:
            service.stdin.close()
            service.wait(timeout=20)
    with (RESULTS / "live.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    wrong = [row for row in rows if not row["same"]]
    print(f"{len(rows)} visits, {len(wrong)} differ from the offline player")
    for row in wrong[:10]:
        print(row)
    return int(bool(wrong))


if __name__ == "__main__":
    sys.exit(main())
