import hmac
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.models import OrganizationMembership, Role, User, UserSession
from app.security import csrf_for, hash_token, now

DB = Annotated[Session, Depends(get_db)]


@dataclass(frozen=True)
class Auth:
    user: User
    session: UserSession


@dataclass(frozen=True)
class Ctx:
    user: User
    session: UserSession
    organization_id: uuid.UUID
    role: Role
    membership_id: uuid.UUID


SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def bearer_token(request: Request) -> tuple[str | None, bool]:
    """Returns (token, from_cookie)."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None, False
    return request.cookies.get(settings.session_cookie_name), True


def get_auth(request: Request, db: DB) -> Auth:
    token, from_cookie = bearer_token(request)
    if not token:
        raise AppError(401, "unauthorized", "Authentication required")
    if from_cookie and request.method not in SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(sent, csrf_for(token)):
            raise AppError(403, "csrf_failed", "Missing or invalid X-CSRF-Token header")
    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == hash_token(token))
    ).first()
    if row is None:
        raise AppError(401, "unauthorized", "Invalid session")
    session, user = row
    if session.revoked_at is not None or session.expires_at <= now():
        raise AppError(401, "session_expired", "Session expired or revoked")
    if not user.is_active:
        raise AppError(401, "unauthorized", "Account is deactivated")
    return Auth(user, session)


CurrentAuth = Annotated[Auth, Depends(get_auth)]


def member(*roles: Role) -> Callable[[Auth, Session], Ctx]:
    def dependency(auth: CurrentAuth, db: DB) -> Ctx:
        org_id = auth.session.organization_id
        if org_id is None:
            raise AppError(403, "organization_not_selected", "Select an organization first")
        m = db.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == auth.user.id,
                OrganizationMembership.is_active,
            )
        )
        if m is None:
            raise AppError(403, "not_a_member", "No active membership in the selected organization")
        if roles and m.role not in roles:
            raise AppError(403, "forbidden", "Role is not allowed to perform this action")
        return Ctx(auth.user, auth.session, org_id, m.role, m.id)

    return dependency


Member = Annotated[Ctx, Depends(member())]
Staff = Annotated[Ctx, Depends(member(Role.DISPATCHER, Role.ADMIN))]
Admin = Annotated[Ctx, Depends(member(Role.ADMIN))]
StockViewer = Annotated[Ctx, Depends(member(Role.ADMIN, Role.DISPATCHER, Role.TECHNICIAN))]
Creator = Annotated[Ctx, Depends(member(Role.REQUESTER, Role.DISPATCHER, Role.ADMIN))]
