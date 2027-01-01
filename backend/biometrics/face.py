"""One-to-one face comparison: find the face, check its quality, turn it into numbers, compare.

This compares two pictures. It cannot tell a living person from a photo or a screen.
"""

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from threading import Lock
from typing import Literal

import cv2
import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray

from backend.biometrics import models

Problem = Literal[
    "picture_unreadable", "no_face", "several_faces", "face_too_small", "too_flat", "too_blurred",
    "model_unavailable",
]
Embedding = NDArray[np.float32]
Image = NDArray[np.uint8]

EMBEDDING_SIZE = 128
MAX_SIDE = 4_096
WORKING_SIDE = 640
DETECTION_SCORE = 0.8

# Quality limits. They only refuse pictures with almost no detail. There is no limit on
# brightness: it hardly changed the scores, and it could refuse darker skin more often.
MIN_FACE_PIXELS = 48
MIN_CONTRAST = 12.0  # standard deviation of the grey aligned face
MIN_SHARPNESS = 12.0  # variance of its Laplacian

# Where SFace expects the eyes, nose and mouth corners.
LANDMARKS = np.array(
    [
        [38.2946, 51.6963],
        [73.5318, 51.5014],
        [56.0252, 71.7366],
        [41.5493, 92.3655],
        [70.7299, 92.2041],
    ],
    dtype=np.float64,
)


@dataclass(frozen=True)
class Reading:
    """An embedding, or the reason there is none."""

    embedding: Embedding | None = None
    problem: Problem | None = None


def decode(picture: bytes) -> Image | None:
    """Read a JPEG or PNG. The size is checked before the picture is unpacked."""
    size = _dimensions(picture)
    if size is None or not 0 < max(size) <= MAX_SIDE:
        return None
    try:
        image = cv2.imdecode(np.frombuffer(picture, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        return None
    return None if image is None else image.astype(np.uint8, copy=False)


def _dimensions(picture: bytes) -> tuple[int, int] | None:
    if picture[:8] == b"\x89PNG\r\n\x1a\n" and picture[12:16] == b"IHDR":
        return int.from_bytes(picture[16:20]), int.from_bytes(picture[20:24])
    if picture[:2] != b"\xff\xd8":
        return None
    at = 2
    while at + 9 <= len(picture) and picture[at] == 0xFF:
        marker, length = picture[at + 1], int.from_bytes(picture[at + 2 : at + 4])
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return (
                int.from_bytes(picture[at + 7 : at + 9]),
                int.from_bytes(picture[at + 5 : at + 7]),
            )
        at += 2 + length
    return None


def align(image: Image, landmarks: NDArray[np.float64]) -> Image:
    """Turn, scale and move the face so that its features sit where SFace expects them."""
    x, y = landmarks[:, 0], landmarks[:, 1]
    one, zero = np.ones(5), np.zeros(5)
    system = np.concatenate([np.stack([x, -y, one, zero], 1), np.stack([y, x, zero, one], 1)])
    a, b, move_x, move_y = np.linalg.lstsq(system, LANDMARKS.T.reshape(-1), rcond=None)[0]
    return cv2.warpAffine(image, np.array([[a, -b, move_x], [b, a, move_y]]), (112, 112))


def similarity(one: Embedding, other: Embedding) -> float:
    """Cosine similarity, from -1 to 1."""
    return float(np.dot(one, other) / (np.linalg.norm(one) * np.linalg.norm(other)))


class FaceReader:
    """Loads the models on first use. Without them every reading says `model_unavailable`."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._lock = Lock()  # the detector keeps its input size between calls

    @property
    def available(self) -> bool:
        """Whether both model files are there. They are checked fully when first used."""
        return all((self._folder / m.name).is_file() for m in (models.DETECTOR, models.EMBEDDER))

    @cached_property
    def _detector(self) -> cv2.FaceDetectorYN:
        content = np.frombuffer(models.read(self._folder, models.DETECTOR), np.uint8)
        return cv2.FaceDetectorYN.create(
            "onnx", content, np.empty(0, np.uint8), (320, 320), DETECTION_SCORE
        )

    @cached_property
    def _embedder(self) -> ort.InferenceSession:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.log_severity_level = 3  # the model triggers hundreds of harmless warnings
        return ort.InferenceSession(
            models.read(self._folder, models.EMBEDDER), options, providers=["CPUExecutionProvider"]
        )

    def read(self, picture: bytes) -> Reading:
        image = decode(picture)
        if image is None:
            return Reading(problem="picture_unreadable")
        try:
            with self._lock:
                return self._read(image)
        except models.ModelUnavailable:
            return Reading(problem="model_unavailable")

    def _read(self, image: Image) -> Reading:
        height, width = image.shape[:2]
        scale = min(1.0, WORKING_SIDE / max(height, width))
        small = cv2.resize(image, None, fx=scale, fy=scale) if scale < 1 else image
        self._detector.setInputSize((small.shape[1], small.shape[0]))
        faces = self._detector.detect(small)[1]
        if faces is None or len(faces) == 0:
            return Reading(problem="no_face")
        if len(faces) > 1:
            return Reading(problem="several_faces")
        face = faces[0].astype(np.float64) / scale
        if min(face[2], face[3]) < MIN_FACE_PIXELS:
            return Reading(problem="face_too_small")

        aligned = align(image, face[4:14].reshape(5, 2))
        grey = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
        if grey.std() < MIN_CONTRAST:
            return Reading(problem="too_flat")
        if cv2.Laplacian(grey, cv2.CV_64F).var() < MIN_SHARPNESS:
            return Reading(problem="too_blurred")

        # SFace takes red, green, blue values from 0 to 255.
        blob = aligned[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32)
        name = self._embedder.get_inputs()[0].name
        embedding = self._embedder.run(None, {name: blob})[0][0]
        return Reading(embedding / np.linalg.norm(embedding))
