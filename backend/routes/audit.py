from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.routes.dependencies import Register, require_issuer
from backend.schemas.verification import AuditCheck, AuditEventOut
from backend.services import audit

router = APIRouter(
    prefix="/audit-events", tags=["audit"], dependencies=[Depends(require_issuer)]
)


@router.get("")
def list_events(
    database: Register,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    before: Annotated[int | None, Query(ge=1)] = None,
) -> list[AuditEventOut]:
    with database.reading() as session:
        return [AuditEventOut.model_validate(e) for e in audit.recent(session, limit, before)]


@router.get("/check")
def check_chain(database: Register) -> AuditCheck:
    with database.reading() as session:
        return AuditCheck.model_validate(audit.verify_chain(session))
