import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.config import settings
from app.deps import DB, CurrentAuth
from app.errors import AppError
from app.models import AuditEvent, Organization, OrganizationMembership, Role, User
from app.security import audit, create_session, csrf_for, now, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    client: Literal["web", "mobile"] = Field(
        "web", description="web: HttpOnly session cookie + CSRF token; mobile: bearer token in the body"
    )


class MembershipOut(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    timezone: str
    role: Role


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]
    current_organization_id: uuid.UUID | None
    current_role: Role | None
    session_expires_at: datetime


class LoginOut(MeOut):
    token: str | None
    csrf_token: str | None


class SelectOrgIn(BaseModel):
    organization_id: uuid.UUID


def memberships_of(db: DB, user_id: uuid.UUID) -> list[MembershipOut]:
    rows = db.execute(
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_active,
            Organization.is_active,
        )
        .order_by(Organization.name)
    ).all()
    return [
        MembershipOut(organization_id=o.id, organization_name=o.name, timezone=o.timezone, role=m.role)
        for m, o in rows
    ]


def me_out(
    user: User, memberships: list[MembershipOut], org_id: uuid.UUID | None, expires: datetime
) -> MeOut:
    role = next((m.role for m in memberships if m.organization_id == org_id), None)
    return MeOut(
        user=UserOut(id=user.id, email=user.email, full_name=user.full_name),
        memberships=memberships,
        current_organization_id=org_id if role else None,
        current_role=role,
        session_expires_at=expires,
    )


def throttled(db: DB, email: str, ip: str) -> bool:
    since = now() - timedelta(minutes=settings.login_window_minutes)
    failed = (
        select(func.count())
        .select_from(AuditEvent)
        .where(AuditEvent.action == "auth.login_failed", AuditEvent.created_at > since)
    )
    by_email = db.scalar(failed.where(AuditEvent.after["email"].astext == email)) or 0
    by_ip = db.scalar(failed.where(AuditEvent.after["ip"].astext == ip)) or 0
    return by_email >= settings.login_max_failures_per_email or by_ip >= settings.login_max_failures_per_ip


@router.post("/login")
def login(body: LoginIn, db: DB, request: Request, response: Response) -> LoginOut:
    email = body.email.strip().lower()[:254]
    ip = request.client.host if request.client else "unknown"
    if throttled(db, email, ip):
        audit(db, "auth.login_throttled", "user", None, after={"email": email, "ip": ip})
        db.commit()
        retry = settings.login_window_minutes * 60
        raise AppError(
            429,
            "too_many_attempts",
            "Too many failed sign-in attempts, try again later",
            {"retry_after_seconds": retry},
            headers={"Retry-After": str(retry)},
        )
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    ok = verify_password(user.password_hash if user else None, body.password)
    if user is None or not ok or not user.is_active:
        reason = "inactive" if user and ok else "bad_credentials"
        audit(
            db,
            "auth.login_failed",
            "user",
            user.id if user else None,
            after={"email": email, "ip": ip, "reason": reason},
        )
        db.commit()
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    memberships = memberships_of(db, user.id)
    org_id = memberships[0].organization_id if len(memberships) == 1 else None
    token, session = create_session(db, user.id, org_id)
    audit(
        db,
        "auth.login",
        "user",
        user.id,
        actor_id=user.id,
        organization_id=org_id,
        after={"client": body.client, "ip": ip},
    )
    db.commit()
    me = me_out(user, memberships, org_id, session.expires_at)
    if body.client == "mobile":
        return LoginOut(token=token, csrf_token=None, **me.model_dump())
    csrf = csrf_for(token)
    max_age = settings.session_ttl_minutes * 60
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf,
        max_age=max_age,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return LoginOut(token=None, csrf_token=csrf, **me.model_dump())


@router.post("/logout", status_code=204)
def logout(auth: CurrentAuth, db: DB, response: Response) -> None:
    auth.session.revoked_at = now()
    db.add(auth.session)
    audit(
        db,
        "auth.session_revoked",
        "session",
        auth.session.id,
        actor_id=auth.user.id,
        organization_id=auth.session.organization_id,
    )
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.get("/me")
def me(auth: CurrentAuth, db: DB) -> MeOut:
    return me_out(
        auth.user, memberships_of(db, auth.user.id), auth.session.organization_id, auth.session.expires_at
    )


@router.post("/organization")
def select_organization(body: SelectOrgIn, auth: CurrentAuth, db: DB) -> MeOut:
    memberships = memberships_of(db, auth.user.id)
    if not any(m.organization_id == body.organization_id for m in memberships):
        raise AppError(403, "not_a_member", "No active membership in this organization")
    auth.session.organization_id = body.organization_id
    db.add(auth.session)
    audit(
        db,
        "auth.organization_selected",
        "session",
        auth.session.id,
        actor_id=auth.user.id,
        organization_id=body.organization_id,
    )
    db.commit()
    return me_out(auth.user, memberships, body.organization_id, auth.session.expires_at)
