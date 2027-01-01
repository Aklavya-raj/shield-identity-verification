from fastapi import APIRouter

from backend.policy.engine import OPTIONAL, REQUIRED
from backend.routes.dependencies import Policy
from backend.schemas.verification import PolicyOut

router = APIRouter(tags=["policy"])


@router.get("/policy")
def show_policy(policy: Policy) -> PolicyOut:
    """The rules in use and what Z3 found at start-up. They cannot be changed from here."""
    return PolicyOut(
        version=policy.version,
        text=policy.text,
        required=list(REQUIRED),
        optional=list(OPTIONAL),
        states=len(policy.machine.states),
        findings=[{"statement": f.statement, "status": f.status} for f in policy.findings],
    )
