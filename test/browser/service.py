"""The real service on a throwaway register, for workflow.mjs. Never opens backend/.data."""

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
import uvicorn

from backend.config import HOST, PORT, Settings
from backend.database.engine import Database
from backend.database.migrate import migrate
from backend.main import create_app
from backend.services import issuer_auth, issuer_key

folder, password = Path(sys.argv[1]), sys.argv[2]
# A grey picture for the test camera, until the first codes are drawn.
cv2.imwrite(str(folder / "blank.jpg"), np.full((720, 1280, 3), 128, np.uint8))
(folder / "blank.jpg").rename(folder / "camera.mjpeg")

# Shorter than the usual 60 seconds, so that the test can watch a request expire.
settings = Settings(database_path=folder / "shield.db", challenge_lifetime=timedelta(seconds=35))
migrate(settings.database_path)
database = Database(settings.database_path)
signer = issuer_key.create()
with database.writing() as session:
    issuer_auth.set_password(session, password)
issuer_key.install_trusted_key(settings.trusted_issuer_path, signer.key.public_key())
issuer_key.save(settings.issuer_key_path, signer, password)
print("Throwaway register ready", datetime.now(UTC).isoformat(timespec="seconds"), flush=True)
uvicorn.run(create_app(settings), host=HOST, port=PORT, log_level="warning")
