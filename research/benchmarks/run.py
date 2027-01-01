"""Measure SHIELD on this computer. Nothing here is simulated, and nobody is waited for.

    backend/.venv/bin/python -m research.benchmarks.run             # 8 runs, about two minutes
    backend/.venv/bin/python -m research.benchmarks.run --runs 1 --out FOLDER   # a quick look

Each run starts a new service, a new Node.js process and a new Python process, with a
temporary register. Close other programs first. Writes raw/timings.csv, raw/memory.csv and
raw/environment.json.
"""

import argparse
import base64
import csv
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import cv2

from backend.biometrics.models import DETECTOR, EMBEDDER
from backend.config import DEFAULT_DATABASE
from research.benchmarks.service import PASSWORD

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
RAW = HERE / "raw"
FACES = ROOT / "research" / "face_comparison" / "data" / "4"  # one rendered person

RUNS, WARM_UP, TRIALS = 8, 10, 40
PHOTO_WARM_UP, PHOTO_TRIALS = 5, 15  # for each picture size; these are slow and steady
MESSAGE_SIZES = (32, 1_000, 7_300, 50_000, 200_000)  # bytes; 7,300 is about a signed credential
PHOTO_SIDES = (112, 320, 640, 960, 1_280)  # pixels
TIMING_FIELDS = ("run_id", "run", "operation", "size", "trial", "warm_up", "ms", "ok")
MEMORY_FIELDS = ("run_id", "run", "process", "after", "megabytes")


def command(*words: str) -> str:
    try:
        return subprocess.run(words, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def environment() -> dict:
    packages = ("cryptography", "fastapi", "uvicorn", "SQLAlchemy", "onnxruntime", "opencv-python-headless",
                "z3-solver", "numpy", "xgboost")
    return {
        "processor": command("sysctl", "-n", "machdep.cpu.brand_string") or platform.processor(),
        "memory_gb": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1),
        "system": f"{platform.system()} {platform.release()}",
        "power": (command("pmset", "-g", "batt").splitlines() or ["unknown"])[0],
        "python": platform.python_version(),
        "node": command("node", "--version"),
        "noble_post_quantum": json.loads(
            (ROOT / "node_modules/@noble/post-quantum/package.json").read_text()
        )["version"],
        "packages": {name: version(name) for name in packages},
        "commit": command("git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"),
    }


def photos() -> dict | None:
    """Rendered pictures of one made-up person, enlarged to several sizes. None if not installed."""
    files = [FACES / "27.png", FACES / "18.png"]
    models = [DEFAULT_DATABASE.parent / "models" / m.name for m in (DETECTOR, EMBEDDER)]
    if not all(path.is_file() for path in (*files, *models)):
        return None

    def jpeg(path: Path, side: int) -> str:
        picture = cv2.resize(cv2.imread(str(path)), (side, side), interpolation=cv2.INTER_CUBIC)
        return base64.b64encode(cv2.imencode(".jpg", picture)[1].tobytes()).decode()

    return {
        "enrol": jpeg(files[0], 640),
        "compare": [{"side": side, "picture": jpeg(files[1], side)} for side in PHOTO_SIDES],
    }


def resident_mb(process: int) -> float:
    return round(int(command("ps", "-o", "rss=", "-p", str(process))) / 1024, 1)


def worker(words: list[str], job: dict) -> tuple[list[dict], float]:
    """Run one measuring process. Returns its rows and its peak memory in MB."""
    done = subprocess.run(
        ["/usr/bin/time", "-l", *words], input=json.dumps(job), cwd=ROOT, capture_output=True, text=True, timeout=300
    )
    if done.returncode:
        raise SystemExit(f"{words[-1]} failed:\n{done.stderr[-2000:]}")
    peak = next(line for line in done.stderr.splitlines() if "maximum resident set size" in line)
    return [json.loads(line) for line in done.stdout.splitlines()], round(int(peak.split()[0]) / 2**20, 1)


def measure(run: int, pictures: dict | None, warm_up: int, trials: int) -> tuple[list[dict], list[dict]]:
    timings, memory = [], []

    def remember(process: str, after: str, megabytes: float) -> None:
        memory.append({"process": process, "after": after, "megabytes": megabytes})

    with tempfile.TemporaryDirectory() as folder:
        service = subprocess.Popen(
            [sys.executable, "-m", "research.benchmarks.service", folder],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
        try:
            assert service.stdout is not None and service.stdin is not None
            base = f"http://127.0.0.1:{int(service.stdout.readline())}"
            job = {"base": base, "password": PASSWORD, "photos": pictures, "messageSizes": MESSAGE_SIZES}
            node = ["node", "--disable-warning=ExperimentalWarning", "research/benchmarks/wallet.mjs"]
            rows, peak = worker(node, {**job, "stage": "plain", "warmUp": warm_up, "trials": trials})
            credential = rows.pop()["credential"]
            timings += rows
            remember("Node.js wallet and desk, peak", "sessions without a photo", peak)
            remember("SHIELD service", "sessions without a photo", resident_mb(service.pid))
            if pictures:
                rows, _ = worker(node, {**job, "stage": "photo", "warmUp": PHOTO_WARM_UP, "trials": min(trials, PHOTO_TRIALS)})
                timings += rows[:-1]
                remember("SHIELD service", "sessions with a photo", resident_mb(service.pid))
        finally:
            service.stdin.close()
            service.wait(timeout=20)
        rows, peak = worker(
            [sys.executable, "-m", "research.benchmarks.library"],
            {
                "run": run, "database": f"{folder}/register.db", "credential": credential, "photos": pictures,
                "message_sizes": MESSAGE_SIZES, "warm_up": warm_up, "trials": trials,
                "photo_warm_up": PHOTO_WARM_UP, "photo_trials": min(trials, PHOTO_TRIALS),
            },
        )
        timings += rows
        remember("Python, all single operations, peak", "everything, models included", peak)
    return timings, memory


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure SHIELD on this computer.")
    parser.add_argument("--runs", type=int, default=RUNS)
    parser.add_argument("--warm-up", type=int, default=WARM_UP)
    parser.add_argument("--trials", type=int, default=TRIALS)
    parser.add_argument("--out", type=Path, default=RAW)
    options = parser.parse_args(arguments)
    pictures = photos()
    options.out.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC)
    runs, timings, memory = [], [], []
    for run in range(1, options.runs + 1):
        run_id = f"{started:%Y%m%dT%H%M%SZ}-{run:02d}"
        runs.append({"run_id": run_id, "load_before": round(os.getloadavg()[0], 2)})
        rows, held = measure(run, pictures, options.warm_up, options.trials)
        timings += [{"run_id": run_id, "run": run, **row} for row in rows]
        memory += [{"run_id": run_id, "run": run, **row} for row in held]
        print(f"{run_id}: {len(rows)} timings, {sum(not r['ok'] for r in rows)} failures", flush=True)
    for name, fields, rows in (("timings", TIMING_FIELDS, timings), ("memory", MEMORY_FIELDS, memory)):
        with (options.out / f"{name}.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fields, lineterminator="\n")
            writer.writeheader()
            for row in rows:
                if "ms" in row:
                    row = {**row, "ms": round(row["ms"], 5), "ok": int(row["ok"]), "warm_up": int(row["warm_up"])}
                writer.writerow(row)
    details = {
        **environment(),
        "started": started.isoformat(timespec="seconds"),
        "finished": datetime.now(UTC).isoformat(timespec="seconds"),
        "warm_up_trials": {"default": options.warm_up, "with_photo": PHOTO_WARM_UP, "policy_proof_at_start": 1},
        "measured_trials": {
            "default": options.trials, "with_photo": min(options.trials, PHOTO_TRIALS),
            "policy_proof_at_start": 3,
        },
        "face_check_measured": pictures is not None,
        "runs": runs,
    }
    (options.out / "environment.json").write_text(json.dumps(details, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
