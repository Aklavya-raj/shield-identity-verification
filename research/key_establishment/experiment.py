"""Can the browser's library and the service's library open each other's messages?

Run from the project folder: backend/.venv/bin/python -m research.key_establishment.experiment
"""

import argparse
import json
import os
import platform
import subprocess
from collections import Counter
from datetime import date
from importlib.metadata import version
from pathlib import Path
from typing import Any, Self

from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey

from research.key_establishment.channel import SealedMessage, open_sealed, seal

HERE = Path(__file__).parent
MESSAGE_SIZES = (0, 1, 32, 1_000, 7_300)  # 7,300 bytes is about one signed credential


class PythonSide:
    name = "python"

    def public_key(self, seed: bytes) -> bytes:
        return MLKEM768PrivateKey.from_seed_bytes(seed).public_key().public_bytes_raw()

    def seal(self, public_key: bytes, message: bytes) -> SealedMessage:
        return seal(public_key, message)

    def open(self, seed: bytes, sealed: SealedMessage) -> bytes | None:
        return open_sealed(MLKEM768PrivateKey.from_seed_bytes(seed), sealed)


class TypeScriptSide:
    """lib/shield/key-establishment.ts, running in Node.js."""

    name = "typescript"

    def __enter__(self) -> Self:
        self._node = subprocess.Popen(
            ["node", str(HERE / "peer.mjs")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        return self

    def __exit__(self, *_: object) -> None:
        self._node.communicate()

    def _ask(self, **request: Any) -> Any:
        assert self._node.stdin and self._node.stdout
        self._node.stdin.write(json.dumps(request) + "\n")
        self._node.stdin.flush()
        answer = self._node.stdout.readline()
        if not answer:
            raise RuntimeError("The Node.js side stopped.")
        return json.loads(answer)

    def public_key(self, seed: bytes) -> bytes:
        return bytes.fromhex(self._ask(op="publicKey", key=seed.hex()))

    def seal(self, public_key: bytes, message: bytes) -> SealedMessage:
        parts = self._ask(op="seal", key=public_key.hex(), message=message.hex())
        return SealedMessage(*map(bytes.fromhex, parts))

    def open(self, seed: bytes, sealed: SealedMessage) -> bytes | None:
        answer = self._ask(op="open", key=seed.hex(), sealed=[part.hex() for part in sealed])
        return None if answer is None else bytes.fromhex(answer)


def flip_one_bit(data: bytes) -> bytes:
    position = int.from_bytes(os.urandom(4)) % (len(data) * 8)
    changed = bytearray(data)
    changed[position // 8] ^= 1 << (position % 8)
    return bytes(changed)


def run(rounds: int) -> dict[str, dict[str, int]]:
    """Count what happened for each sender and recipient. Every round uses new keys."""
    results: dict[str, dict[str, int]] = {}
    with TypeScriptSide() as typescript:
        sides = (PythonSide(), typescript)
        for sender in sides:
            for recipient in sides:
                counts: Counter[str] = Counter(rounds=rounds)
                for i in range(rounds):
                    seed, other_seed = os.urandom(64), os.urandom(64)
                    message = os.urandom(MESSAGE_SIZES[i % len(MESSAGE_SIZES)])
                    sealed = sender.seal(recipient.public_key(seed), message)
                    counts["opened"] += recipient.open(seed, sealed) == message
                    for part in SealedMessage._fields:
                        changed = sealed._replace(**{part: flip_one_bit(getattr(sealed, part))})
                        counts[f"refused_changed_{part}"] += recipient.open(seed, changed) is None
                    counts["refused_wrong_recipient"] += recipient.open(other_seed, sealed) is None
                results[f"{sender.name} to {recipient.name}"] = dict(counts)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=200)
    rounds = parser.parse_args().rounds
    noble = json.loads((HERE.parents[1] / "node_modules/@noble/post-quantum/package.json").read_text())
    node = subprocess.run(["node", "--version"], capture_output=True, text=True, check=True)
    report = {
        "date": date.today().isoformat(),
        "machine": f"{platform.system()} {platform.machine()}",
        "versions": {
            "python": platform.python_version(),
            "cryptography": version("cryptography"),
            "node": node.stdout.strip(),
            "@noble/post-quantum": noble["version"],
        },
        "message_sizes": MESSAGE_SIZES,
        "results": run(rounds),
    }
    text = json.dumps(report, indent=2) + "\n"
    (HERE / "results.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
