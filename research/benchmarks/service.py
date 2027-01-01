"""A temporary SHIELD service for the benchmarks, in a process of its own.

    python -m research.benchmarks.service FOLDER

Prints the port, then serves until its input closes. Uses only FOLDER, never the real register.
"""

import socket
import sys
import threading
from pathlib import Path

import uvicorn

from backend.biometrics.models import DETECTOR, EMBEDDER
from backend.config import DEFAULT_DATABASE, Settings
from backend.database.engine import Database
from backend.database.migrate import migrate
from backend.main import create_app
from backend.services import issuer_auth, issuer_key

PASSWORD = "temporary measuring password"


def main() -> int:
    settings = Settings(database_path=Path(sys.argv[1]) / "register.db")
    signer = issuer_key.create()
    issuer_key.save(settings.issuer_key_path, signer, PASSWORD)
    issuer_key.install_trusted_key(settings.trusted_issuer_path, signer.key.public_key())
    installed = DEFAULT_DATABASE.parent / "models"
    if all((installed / model.name).is_file() for model in (DETECTOR, EMBEDDER)):
        settings.face_models_path.symlink_to(installed)
    migrate(settings.database_path)
    database = Database(settings.database_path)
    with database.writing() as session:
        issuer_auth.set_password(session, PASSWORD)
    database.engine.dispose()

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning")
    )

    def stop_when_input_closes() -> None:
        sys.stdin.read()
        server.should_exit = True

    threading.Thread(target=stop_when_input_closes, daemon=True).start()
    print(port, flush=True)
    server.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
