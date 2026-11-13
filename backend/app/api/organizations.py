import uuid

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import DB, Admin, Member
from app.errors import not_found
from app.models import Organization, OrganizationMembership, Property, Role, User

router = APIRouter(tags=["organizations"])


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    timezone: str
    currency: str


class StaffOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool


class PropertyOut(BaseModel):
    id: uuid.UUID
    name: str
    address: str
    contact_instructions: str | None


@router.get("/organizations/current")
def current_organization(ctx: Member, db: DB) -> OrganizationOut:
    org = db.get_one(Organization, ctx.organization_id)
    return OrganizationOut(id=org.id, name=org.name, timezone=org.timezone, currency=org.currency)


@router.get("/staff")
def list_staff(ctx: Admin, db: DB) -> list[StaffOut]:
    rows = db.execute(
        select(OrganizationMembership, User)
        .join(User, User.id == OrganizationMembership.user_id)
        .where(OrganizationMembership.organization_id == ctx.organization_id)
        .order_by(User.full_name)
        .limit(500)
    ).all()
    return [
        StaffOut(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role, is_active=m.is_active)
        for m, u in rows
    ]


@router.get("/properties/{property_id}")
def get_property(property_id: uuid.UUID, ctx: Member, db: DB) -> PropertyOut:
    p = db.scalar(
        select(Property).where(Property.id == property_id, Property.organization_id == ctx.organization_id)
    )
    if p is None:
        raise not_found("Property")
    return PropertyOut(id=p.id, name=p.name, address=p.address, contact_instructions=p.contact_instructions)
