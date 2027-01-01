from fastapi import APIRouter, Response
from sqlalchemy.exc import SQLAlchemyError

from backend.database.migrate import is_current
from backend.routes.dependencies import Register
from backend.schemas.verification import Health
from backend.services import issuer_auth

VERSION = "0.11.0"

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, responses={503: {"model": Health}})
def health(database: Register, response: Response) -> Health:
    """Ready only when the register can be read and its tables are up to date."""
    try:
        if is_current(database.engine):
            with database.reading() as session:
                return Health(
                    status="ok",
                    database="ok",
                    issuer_configured=issuer_auth.is_configured(session),
                    version=VERSION,
                )
        problem = "needs_migration"
    except SQLAlchemyError:
        problem = "unavailable"
    response.status_code = 503
    return Health(
        status="not_ready", database=problem, issuer_configured=False, version=VERSION
    )
