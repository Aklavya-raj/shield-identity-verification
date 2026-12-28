"""Hash-linked audit log.

Each entry includes the hash of the one before it, so editing or removing an
earlier entry is detectable. Removing the newest entries is not detectable from
the log alone.

Entries hold only fixed codes and random identifiers. There is deliberately no
free-text or data field, so names, identity numbers and images cannot be logged.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import AuditEvent

GENESIS_HASH = "0" * 64
CODE = re.compile(r"[a-z][a-z0-9_]{0,63}")
SUBJECT = re.compile(r"[a-z]{3}_[0-9a-f]{32}")

AuditResult = Literal["success", "rejected"]


@dataclass(frozen=True)
class ChainCheck:
    valid: bool
    events: int
    first_invalid_sequence: int | None


def _hash(event: AuditEvent) -> str:
    content = {
        "sequence": event.sequence,
        "occurred_at": event.occurred_at.astimezone(UTC).isoformat(timespec="microseconds"),
        "action": event.action,
        "result": event.result,
        "reason": event.reason,
        "subject_id": event.subject_id,
        "previous_hash": event.previous_hash,
    }
    encoded = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def record(
    session: Session,
    now: datetime,
    action: str,
    result: AuditResult = "success",
    reason: str | None = None,
    subject_id: str | None = None,
) -> None:
    """Add an entry in the caller's transaction, which must be a writing one."""
    for code in (action, reason):
        if code is not None and not CODE.fullmatch(code):
            raise ValueError("Audit actions and reasons must be fixed codes")
    if subject_id is not None and not SUBJECT.fullmatch(subject_id):
        raise ValueError("Audit subjects must be random identifiers")

    last = session.scalar(select(AuditEvent).order_by(AuditEvent.sequence.desc()).limit(1))
    event = AuditEvent(
        sequence=last.sequence + 1 if last else 1,
        occurred_at=now,
        action=action,
        result=result,
        reason=reason,
        subject_id=subject_id,
        previous_hash=last.hash if last else GENESIS_HASH,
    )
    event.hash = _hash(event)
    session.add(event)
    session.flush()


def recent(session: Session, limit: int, before: int | None = None) -> list[AuditEvent]:
    query = select(AuditEvent).order_by(AuditEvent.sequence.desc()).limit(limit)
    if before is not None:
        query = query.where(AuditEvent.sequence < before)
    return list(session.scalars(query))


def verify_chain(session: Session) -> ChainCheck:
    previous = GENESIS_HASH
    count = 0
    query = select(AuditEvent).order_by(AuditEvent.sequence).execution_options(yield_per=500)
    for event in session.scalars(query):
        count += 1
        if (
            event.sequence != count
            or event.previous_hash != previous
            or event.hash != _hash(event)
        ):
            return ChainCheck(False, count, event.sequence)
        previous = event.hash
    return ChainCheck(True, count, None)
