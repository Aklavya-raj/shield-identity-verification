"""Local commands: migrate, set-issuer-password, seed, check-audit, serve."""

import argparse
import getpass
import sys
from datetime import UTC, datetime, timedelta

from backend.config import HOST, PORT, Settings
from backend.database.engine import Database
from backend.database.migrate import is_current, migrate
from backend.main import create_app
from backend.seed import seed
from backend.services import audit, issuer_auth


def set_issuer_password(database: Database) -> int:
    password = getpass.getpass("New issuer password (12 or more characters): ")
    if password != getpass.getpass("Repeat it: "):
        print("The passwords do not match. Nothing was changed.")
        return 1
    try:
        with database.writing() as session:
            issuer_auth.set_password(session, password)
            audit.record(session, datetime.now(UTC), "issuer_password_set")
    except ValueError as error:
        print(f"{error}. Nothing was changed.")
        return 1
    print("Issuer password saved. Restart the service if it is running.")
    return 0


def check_audit(database: Database) -> int:
    with database.reading() as session:
        check = audit.verify_chain(session)
    if check.valid:
        print(f"Audit log is intact: {check.events} events.")
        return 0
    print(f"Audit log has been altered at event {check.first_invalid_sequence}.")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="backend.manage", description=__doc__)
    parser.add_argument(
        "command", choices=["migrate", "set-issuer-password", "seed", "check-audit", "serve"]
    )
    parser.add_argument(
        "--sign-in-minutes",
        type=int,
        choices=range(1, 31),
        default=30,
        metavar="1-30",
        help="with serve: end the issuer sign-in sooner, to demonstrate expiry",
    )
    arguments = parser.parse_args()
    command = arguments.command
    settings = Settings(issuer_session_lifetime=timedelta(minutes=arguments.sign_in_minutes))
    path = settings.database_path

    if command == "migrate":
        migrate(path)
        print(f"Register is ready at {path}")
        return 0

    if not path.exists():
        print("There is no register yet. Run the migrate command first.")
        return 1
    database = Database(path)
    if not is_current(database.engine):
        print("The register's tables are out of date. Run the migrate command first.")
        return 1

    if command == "set-issuer-password":
        return set_issuer_password(database)
    if command == "check-audit":
        return check_audit(database)
    if command == "seed":
        with database.writing() as session:
            added = seed(session, datetime.now(UTC))
        print(f"Added {added} fictional students.")
        return 0

    import uvicorn

    database.engine.dispose()
    uvicorn.run(create_app(settings), host=HOST, port=PORT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
