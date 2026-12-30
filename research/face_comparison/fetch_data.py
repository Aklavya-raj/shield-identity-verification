"""Fetch a small part of DigiFace-1M: computer-rendered faces of people who do not exist.

Licence: Microsoft Research Use of Data Agreement 1.0, non-commercial research only.
Only the chosen images are read out of the 2.9 GB file. The data stays out of Git.
"""

import hashlib
import io
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import RLock

import httpx

URL = (
    "https://facesyntheticspubwedata.z6.web.core.windows.net/"
    "wacv-2023/subjects_0-1999_72_imgs.zip"
)
SIZE = 2_938_553_163
DATA = Path(__file__).parent / "data"
PEOPLE = 600
# Two from each of the four sets of accessories (images 0-17, 18-35, 36-53, 54-71).
IMAGES = (0, 9, 18, 27, 36, 45, 54, 63)


class RemoteFile(io.RawIOBase):
    """Reads parts of a file on a web server, so that zipfile can open it."""

    def __init__(self, client: httpx.Client) -> None:
        self.client, self.position = client, 0
        self.size = SIZE

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = offset + (0, self.position, self.size)[whence]
        return self.position

    def readinto(self, buffer: memoryview) -> int:  # type: ignore[override]
        end = min(self.position + len(buffer), self.size)
        if end <= self.position:
            return 0
        reply = self.client.get(URL, headers={"Range": f"bytes={self.position}-{end - 1}"})
        if reply.status_code != 206:
            raise OSError(f"Expected a partial reply, got {reply.status_code}")
        buffer[: len(reply.content)] = reply.content
        self.position += len(reply.content)
        return len(reply.content)


def main() -> int:
    people = int(sys.argv[1]) if len(sys.argv) > 1 else PEOPLE
    with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=12)) as client:
        listing = zipfile.ZipFile(io.BufferedReader(RemoteFile(client), 1 << 20))
        by_name = {
            "/".join(Path(item.filename).parts[-2:]): item
            for item in listing.infolist()
            if item.filename.endswith(".png")
        }
        wanted = [f"{person}/{image}.png" for person in range(people) for image in IMAGES]
        missing = [name for name in wanted if not (DATA / name).exists()]

        def fetch(name: str) -> None:
            # One request per image: its data, and a little more for the zip header.
            source = io.BufferedReader(RemoteFile(client), by_name[name].compress_size + 256)
            part = zipfile.ZipFile.__new__(zipfile.ZipFile)
            part.__dict__.update(listing.__dict__, fp=source, _fileRefCnt=1, _lock=RLock())
            content = part.read(by_name[name])  # zipfile checks the CRC
            path = DATA / name
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".new")
            temporary.write_bytes(content)
            temporary.replace(path)

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(fetch, missing))
    digest = hashlib.sha256()
    for name in wanted:
        digest.update(name.encode() + hashlib.sha256((DATA / name).read_bytes()).digest())
    print(f"{len(wanted)} images of {people} rendered people. SHA-256 {digest.hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
