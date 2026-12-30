"""The two pretrained models, fetched once and checked against fixed hashes.

YuNet finds faces (MIT licence). SFace turns a face into 128 numbers (Apache 2.0).
Both come from OpenCV Zoo. They are not stored in this repository.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.request import urlopen

_SOURCE = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/"
    "eb9f4f2d4b79b58e5513b5d25d5f0243a8357bf4/models/"
)


@dataclass(frozen=True)
class ModelFile:
    name: str
    folder: str
    sha256: str
    size: int

    @property
    def url(self) -> str:
        return f"{_SOURCE}{self.folder}/{self.name}"


DETECTOR = ModelFile(
    "face_detection_yunet_2026may.onnx",
    "face_detection_yunet",
    "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0",
    229_738,
)
EMBEDDER = ModelFile(
    "face_recognition_sface_2021dec.onnx",
    "face_recognition_sface",
    "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    38_696_353,
)


class ModelUnavailable(Exception):
    """A model file is missing or is not the expected one."""


def read(folder: Path, model: ModelFile) -> bytes:
    """The model's bytes, only if they are exactly the expected ones."""
    try:
        content = (folder / model.name).read_bytes()
    except OSError as error:
        raise ModelUnavailable(f"{model.name} is missing. Run fetch-face-models.") from error
    if hashlib.sha256(content).hexdigest() != model.sha256:
        raise ModelUnavailable(f"{model.name} is not the expected file.")
    return content


def fetch(folder: Path) -> None:
    """Download what is missing. This is the only step that needs the internet."""
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for model in (DETECTOR, EMBEDDER):
        try:
            read(folder, model)
            continue
        except ModelUnavailable:
            pass
        with urlopen(model.url, timeout=60) as reply:  # noqa: S310 (fixed https address)
            content = reply.read(model.size + 1)
        if hashlib.sha256(content).hexdigest() != model.sha256:
            raise ModelUnavailable(f"The download of {model.name} is not the expected file.")
        temporary = folder / f"{model.name}.new"
        temporary.write_bytes(content)
        temporary.replace(folder / model.name)
