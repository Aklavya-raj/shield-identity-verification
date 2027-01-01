"""Local commands: migrate, set-issuer-password, seed, check-audit, check-policy, fetch-face-models,
serve."""

import argparse
import getpass
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.biometrics import models
from backend.config import HOST, PORT, Settings
from backend.database.engine import Database
from backend.database.migrate import is_current, migrate
from backend.main import create_app
from backend.policy import engine
from backend.policy.language import PolicyError
from backend.seed import seed
from backend.services import audit, credentials, issuer_auth, issuer_key


def set_issuer_password(
    database: Database, settings: Settings, replace_issuer_key: bool = False
) -> int:
    """Set the password. The first time, also create the issuer's signing key."""
    signer = None
    with database.reading() as session:
        in_use = settings.trusted_issuer_path.exists() or credentials.any_signed(session)
    if in_use and not settings.issuer_key_path.exists() and not replace_issuer_key:
        print(
            f"The issuer's signing key is missing: {settings.issuer_key_path}\n"
            "Put it back from a copy if you can. A new key makes every credential issued so far\n"
            "invalid. To accept that, add --replace-issuer-key. Nothing was changed."
        )
        return 1
    if settings.issuer_key_path.exists():
        current = getpass.getpass("Current issuer password: ")
        signer = issuer_key.unlock(settings.issuer_key_path, current)
        if signer is None:
            print("That password does not open the signing key. Nothing was changed.")
            return 1
    password = getpass.getpass("New issuer password (12 or more characters): ")
    if password != getpass.getpass("Repeat it: "):
        print("The passwords do not match. Nothing was changed.")
        return 1
    now = datetime.now(UTC)
    try:
        with database.writing() as session:
            issuer_auth.set_password(session, password)
            audit.record(session, now, "issuer_password_set")
            if signer is None:
                signer = issuer_key.create()
                audit.record(session, now, "issuer_key_created", subject_id=signer.issuer_id)
                print("Creating the issuer's signing key and installing its public half.")
            # Last, so that a failure here also undoes the password change. The private key
            # goes first: a public key that verifiers trust must never be without it.
            issuer_key.save(settings.issuer_key_path, signer, password)
            if issuer_key.installed_key(settings.trusted_issuer_path) != signer.key.public_key():
                issuer_key.install_trusted_key(
                    settings.trusted_issuer_path, signer.key.public_key()
                )
    except ValueError as error:
        print(f"{error}. Nothing was changed.")
        return 1
    print("Issuer password saved. Restart the service if it is running.")
    return 0


def add_demo_students(database: Database, settings: Settings) -> int:
    signer = issuer_key.unlock(
        settings.issuer_key_path, getpass.getpass("Issuer password, to sign the credentials: ")
    )
    if signer is None:
        print("There is no signing key for that password. Run set-issuer-password first.")
        return 1
    with database.writing() as session:
        added = seed(session, datetime.now(UTC), signer)
    print(f"Added {added} fictional students.")
    return 0


def check_audit(database: Database) -> int:
    with database.reading() as session:
        check = audit.verify_chain(session)
    if check.valid:
        print(f"Audit log is intact: {check.events} events.")
        return 0
    print(f"Audit log has been altered at event {check.first_invalid_sequence}.")
    return 1


def check_policy(path: Path) -> int:
    """Show what the solver found, with the combination that breaks a rule."""
    try:
        checked = engine.read(path)
    except PolicyError as error:
        print(f"Refused: {error}")
        return 1
    print(f"Policy {checked.version}: {len(checked.machine.states)} states.")
    for finding in checked.findings:
        print(f"{finding.status.upper():<13} {finding.statement}")
        if finding.status == "violated" and finding.example:
            print("              " + ", ".join(f"{k}={v}" for k, v in finding.example.items()))
    print("The service can use this policy." if checked.proved else "The service refuses this policy.")
    return 0 if checked.proved else 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="backend.manage", description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "migrate",
            "set-issuer-password",
            "seed",
            "check-audit",
            "check-policy",
            "fetch-face-models",
            "serve",
        ],
    )
    parser.add_argument(
        "--policy", type=Path, help="with check-policy: check this file instead of the one in use"
    )
    parser.add_argument(
        "--replace-issuer-key",
        action="store_true",
        help="with set-issuer-password: if the signing key is lost, make a new one",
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

    if command == "check-policy":
        return check_policy(arguments.policy or settings.policy_path)

    if command == "fetch-face-models":
        try:
            models.fetch(settings.face_models_path)
        except (OSError, models.ModelUnavailable) as error:
            print(f"The face models were not installed: {error}")
            return 1
        print(f"Face models are ready in {settings.face_models_path}")
        return 0

    if not path.exists():
        print("There is no register yet. Run the migrate command first.")
        return 1
    database = Database(path)
    if not is_current(database.engine):
        print("The register's tables are out of date. Run the migrate command first.")
        return 1

    if command == "set-issuer-password":
        return set_issuer_password(database, settings, arguments.replace_issuer_key)
    if command == "check-audit":
        return check_audit(database)
    if command == "seed":
        return add_demo_students(database, settings)

    import uvicorn

    database.engine.dispose()
    try:
        app = create_app(settings)
    except PolicyError as error:
        print(f"{error} The service was not started.")
        return 1
    uvicorn.run(app, host=HOST, port=PORT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
