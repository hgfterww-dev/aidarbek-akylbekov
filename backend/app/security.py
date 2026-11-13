import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AuditEvent, UserSession

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("timing-equalizer")


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return hasher.verify(password_hash or DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_for(token: str) -> str:
    return hashlib.sha256(f"csrf:{token}".encode()).hexdigest()[:40]


def now() -> datetime:
    return datetime.now(UTC)


def create_session(
    db: Session, user_id: uuid.UUID, organization_id: uuid.UUID | None
) -> tuple[str, UserSession]:
    token = secrets.token_urlsafe(32)
    session = UserSession(
        token_hash=hash_token(token),
        user_id=user_id,
        organization_id=organization_id,
        expires_at=now() + timedelta(minutes=settings.session_ttl_minutes),
    )
    db.add(session)
    return token, session


def audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Any = None,
    *,
    organization_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditEvent(
            organization_id=organization_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            before=before,
            after=after,
        )
    )
