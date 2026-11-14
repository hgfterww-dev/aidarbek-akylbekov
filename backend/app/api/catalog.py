import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.crud import Page, PageParams, get_or_404, like, paginate, ref_or_422, snapshot
from app.deps import DB, Admin, Ctx, Member, Staff, StockViewer
from app.errors import AppError
from app.models import (
    Asset,
    AssetStatus,
    InventoryItem,
    InventoryMovement,
    OrganizationMembership,
    Property,
    PropertyAccess,
    Role,
    ServiceCategory,
    User,
)
from app.security import audit

router = APIRouter(tags=["catalog"])
Pg = Annotated[PageParams, Query()]
Name = Annotated[str, Field(min_length=1, max_length=200)]


def granted_properties(ctx: Ctx) -> Any:
    """Property ids a requester may use (ASSET-03)."""
    return select(PropertyAccess.property_id).where(
        PropertyAccess.organization_id == ctx.organization_id, PropertyAccess.user_id == ctx.user.id
    )


def may_use_property(db: Session, ctx: Ctx, property_id: uuid.UUID) -> bool:
    return ctx.role != Role.REQUESTER or property_id in set(db.scalars(granted_properties(ctx)))


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def apply_patch(db: Session, ctx: Ctx, obj: Any, data: dict[str, Any], entity: str) -> None:
    if not data:
        return
    before = snapshot(obj, list(data))
    for k, v in data.items():
        setattr(obj, k, v)
    audit(
        db,
        f"{entity}.updated",
        entity,
        obj.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before=before,
        after=snapshot(obj, list(data)),
    )


def created(db: Session, ctx: Ctx, obj: Any, entity: str, fields: list[str]) -> None:
    db.add(obj)
    db.flush()
    audit(
        db,
        f"{entity}.created",
        entity,
        obj.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after=snapshot(obj, fields),
    )
    db.commit()


# Categories


class CategoryIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=120)]
    description: Annotated[str, Field(max_length=2000)] = ""
    required_skills: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=64)]], Field(max_length=20)
    ] = []
    default_duration_minutes: Annotated[int, Field(ge=30, le=24 * 60)] = 60
    is_enabled: bool = True


class CategoryPatch(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    required_skills: list[Annotated[str, Field(min_length=1, max_length=64)]] | None = None
    default_duration_minutes: Annotated[int, Field(ge=30, le=24 * 60)] | None = None
    is_enabled: bool | None = None


class CategoryOut(Out):
    id: uuid.UUID
    name: str
    description: str
    required_skills: list[str]
    default_duration_minutes: int
    is_enabled: bool


CATEGORY_FIELDS = list(CategoryIn.model_fields)


@router.get("/categories")
def list_categories(ctx: Member, db: DB, include_disabled: bool = False) -> list[CategoryOut]:
    stmt = select(ServiceCategory).where(ServiceCategory.organization_id == ctx.organization_id)
    if not include_disabled or ctx.role == Role.REQUESTER:
        stmt = stmt.where(ServiceCategory.is_enabled)
    return [CategoryOut.model_validate(c) for c in db.scalars(stmt.order_by(ServiceCategory.name).limit(500))]


@router.post("/categories", status_code=201)
def create_category(body: CategoryIn, ctx: Admin, db: DB) -> CategoryOut:
    c = ServiceCategory(organization_id=ctx.organization_id, **body.model_dump())
    created(db, ctx, c, "category", CATEGORY_FIELDS)
    return CategoryOut.model_validate(c)


@router.patch("/categories/{category_id}")
def update_category(category_id: uuid.UUID, body: CategoryPatch, ctx: Admin, db: DB) -> CategoryOut:
    c = get_or_404(db, ServiceCategory, category_id, ctx.organization_id, "Category")
    apply_patch(db, ctx, c, body.model_dump(exclude_unset=True, exclude_none=True), "category")
    db.commit()
    return CategoryOut.model_validate(c)


# Properties


class PropertyIn(BaseModel):
    name: Name
    address: Annotated[str, Field(min_length=3, max_length=500)]
    contact_instructions: Annotated[str, Field(max_length=2000)] | None = None


class PropertyPatch(BaseModel):
    name: Name | None = None
    address: Annotated[str, Field(min_length=3, max_length=500)] | None = None
    contact_instructions: Annotated[str, Field(max_length=2000)] | None = None
    is_active: bool | None = None


class PropertyOut(Out):
    id: uuid.UUID
    name: str
    address: str
    contact_instructions: str | None
    is_active: bool


@router.get("/properties")
def list_properties(
    ctx: Member, db: DB, p: Pg, q: str | None = Query(None, max_length=100)
) -> Page[PropertyOut]:
    stmt = select(Property).where(Property.organization_id == ctx.organization_id)
    if ctx.role in (Role.REQUESTER, Role.TECHNICIAN):
        stmt = stmt.where(Property.is_active)
    if ctx.role == Role.REQUESTER:
        stmt = stmt.where(Property.id.in_(granted_properties(ctx)))
    if q:
        stmt = stmt.where(or_(Property.name.ilike(like(q)), Property.address.ilike(like(q))))
    rows, total = paginate(db, stmt.order_by(Property.name, Property.id), p)
    return Page(
        items=[PropertyOut.model_validate(r) for r in rows], total=total, page=p.page, page_size=p.page_size
    )


@router.get("/properties/{property_id}")
def get_property(property_id: uuid.UUID, ctx: Member, db: DB) -> PropertyOut:
    prop = get_or_404(db, Property, property_id, ctx.organization_id, "Property")
    if not may_use_property(db, ctx, prop.id):
        raise AppError(404, "not_found", "Property not found")
    return PropertyOut.model_validate(prop)


@router.post("/properties", status_code=201)
def create_property(body: PropertyIn, ctx: Staff, db: DB) -> PropertyOut:
    obj = Property(organization_id=ctx.organization_id, **body.model_dump())
    created(db, ctx, obj, "property", list(PropertyIn.model_fields))
    return PropertyOut.model_validate(obj)


@router.patch("/properties/{property_id}")
def update_property(property_id: uuid.UUID, body: PropertyPatch, ctx: Staff, db: DB) -> PropertyOut:
    obj = get_or_404(db, Property, property_id, ctx.organization_id, "Property")
    apply_patch(db, ctx, obj, body.model_dump(exclude_unset=True, exclude_none=True), "property")
    db.commit()
    return PropertyOut.model_validate(obj)


class RequesterOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    granted: bool


class AccessIn(BaseModel):
    user_ids: Annotated[list[uuid.UUID], Field(max_length=500)]


def requesters_of(db: Session, ctx: Ctx, property_id: uuid.UUID) -> list[RequesterOut]:
    granted = set(
        db.scalars(
            select(PropertyAccess.user_id).where(
                PropertyAccess.organization_id == ctx.organization_id,
                PropertyAccess.property_id == property_id,
            )
        )
    )
    rows = db.execute(
        select(User)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == ctx.organization_id,
            OrganizationMembership.role == Role.REQUESTER,
            OrganizationMembership.is_active,
        )
        .order_by(User.full_name)
        .limit(500)
    ).scalars()
    return [
        RequesterOut(user_id=u.id, full_name=u.full_name, email=u.email, granted=u.id in granted)
        for u in rows
    ]


@router.get("/properties/{property_id}/requesters")
def property_requesters(property_id: uuid.UUID, ctx: Staff, db: DB) -> list[RequesterOut]:
    """Active requesters of the organization and whether each may file requests for this property."""
    get_or_404(db, Property, property_id, ctx.organization_id, "Property")
    return requesters_of(db, ctx, property_id)


@router.put("/properties/{property_id}/requesters")
def set_property_requesters(property_id: uuid.UUID, body: AccessIn, ctx: Staff, db: DB) -> list[RequesterOut]:
    get_or_404(db, Property, property_id, ctx.organization_id, "Property")
    wanted = set(body.user_ids)
    allowed = {r.user_id for r in requesters_of(db, ctx, property_id)}
    if bad := wanted - allowed:
        raise AppError(
            422,
            "invalid_reference",
            "Only active requesters of this organization can be granted access",
            {"field": "user_ids", "user_ids": sorted(str(b) for b in bad)},
        )
    rows = db.scalars(
        select(PropertyAccess).where(
            PropertyAccess.organization_id == ctx.organization_id, PropertyAccess.property_id == property_id
        )
    ).all()
    before = {r.user_id for r in rows}
    for r in rows:
        if r.user_id not in wanted:
            db.delete(r)
    for uid in wanted - before:
        db.add(PropertyAccess(organization_id=ctx.organization_id, property_id=property_id, user_id=uid))
    audit(
        db,
        "property.access_changed",
        "property",
        property_id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before={"requesters": sorted(str(u) for u in before)},
        after={"requesters": sorted(str(u) for u in wanted)},
    )
    db.commit()
    return requesters_of(db, ctx, property_id)


# Assets


class AssetIn(BaseModel):
    property_id: uuid.UUID
    category_id: uuid.UUID | None = None
    code: Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")]
    name: Name
    asset_type: Annotated[str, Field(max_length=120)] | None = None
    serial_number: Annotated[str, Field(max_length=120)] | None = None
    installed_on: date | None = None
    status: AssetStatus = AssetStatus.ACTIVE
    notes: Annotated[str, Field(max_length=5000)] = ""


class AssetPatch(BaseModel):
    category_id: uuid.UUID | None = None
    name: Name | None = None
    asset_type: Annotated[str, Field(max_length=120)] | None = None
    serial_number: Annotated[str, Field(max_length=120)] | None = None
    installed_on: date | None = None
    status: AssetStatus | None = None
    notes: Annotated[str, Field(max_length=5000)] | None = None


class AssetOut(Out):
    id: uuid.UUID
    property_id: uuid.UUID
    category_id: uuid.UUID | None
    code: str
    name: str
    asset_type: str | None
    serial_number: str | None
    installed_on: date | None
    status: AssetStatus
    notes: str


@router.get("/assets")
def list_assets(
    ctx: Member,
    db: DB,
    p: Pg,
    property_id: uuid.UUID | None = None,
    status: AssetStatus | None = None,
    q: str | None = Query(None, max_length=100),
) -> Page[AssetOut]:
    stmt = select(Asset).where(Asset.organization_id == ctx.organization_id)
    if ctx.role == Role.REQUESTER:
        stmt = stmt.where(Asset.property_id.in_(granted_properties(ctx)))
    if property_id:
        stmt = stmt.where(Asset.property_id == property_id)
    if status:
        stmt = stmt.where(Asset.status == status)
    if q:
        stmt = stmt.where(or_(Asset.code.ilike(like(q)), Asset.name.ilike(like(q))))
    rows, total = paginate(db, stmt.order_by(Asset.code), p)
    return Page(
        items=[AssetOut.model_validate(r) for r in rows], total=total, page=p.page, page_size=p.page_size
    )


@router.get("/assets/{asset_id}")
def get_asset(asset_id: uuid.UUID, ctx: Member, db: DB) -> AssetOut:
    asset = get_or_404(db, Asset, asset_id, ctx.organization_id, "Asset")
    if not may_use_property(db, ctx, asset.property_id):
        raise AppError(404, "not_found", "Asset not found")
    return AssetOut.model_validate(asset)


@router.post("/assets", status_code=201)
def create_asset(body: AssetIn, ctx: Staff, db: DB) -> AssetOut:
    ref_or_422(db, Property, body.property_id, ctx.organization_id, "property_id")
    if body.category_id:
        ref_or_422(db, ServiceCategory, body.category_id, ctx.organization_id, "category_id")
    obj = Asset(organization_id=ctx.organization_id, **body.model_dump())
    created(db, ctx, obj, "asset", list(AssetIn.model_fields))
    return AssetOut.model_validate(obj)


@router.patch("/assets/{asset_id}")
def update_asset(asset_id: uuid.UUID, body: AssetPatch, ctx: Staff, db: DB) -> AssetOut:
    obj = get_or_404(db, Asset, asset_id, ctx.organization_id, "Asset")
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    if data.get("category_id"):
        ref_or_422(db, ServiceCategory, data["category_id"], ctx.organization_id, "category_id")
    if obj.status == AssetStatus.RETIRED and data.get("status", AssetStatus.RETIRED) != AssetStatus.RETIRED:
        raise AppError(409, "asset_retired", "A retired asset cannot be reactivated")
    apply_patch(db, ctx, obj, data, "asset")
    db.commit()
    return AssetOut.model_validate(obj)


# Inventory


class ItemIn(BaseModel):
    code: Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")]
    name: Name
    unit: Annotated[str, Field(min_length=1, max_length=32)]
    reorder_threshold: Annotated[int, Field(ge=0, le=1_000_000)] = 0
    unit_price: Annotated[int, Field(ge=0, le=10**12)]


class ItemPatch(BaseModel):
    name: Name | None = None
    unit: Annotated[str, Field(min_length=1, max_length=32)] | None = None
    reorder_threshold: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    unit_price: Annotated[int, Field(ge=0, le=10**12)] | None = None
    is_active: bool | None = None


class ItemOut(Out):
    id: uuid.UUID
    code: str
    name: str
    unit: str
    quantity: int
    reorder_threshold: int
    unit_price: int
    is_active: bool
    low_stock: bool = False


class StockAdditionIn(BaseModel):
    quantity: Annotated[int, Field(gt=0, le=1_000_000)]
    reason: Annotated[str, Field(min_length=3, max_length=500)]


def item_out(i: InventoryItem) -> ItemOut:
    out = ItemOut.model_validate(i)
    out.low_stock = i.quantity <= i.reorder_threshold
    return out


@router.get("/inventory")
def list_inventory(
    ctx: StockViewer, db: DB, p: Pg, low_stock: bool = False, q: str | None = Query(None, max_length=100)
) -> Page[ItemOut]:
    stmt = select(InventoryItem).where(InventoryItem.organization_id == ctx.organization_id)
    if low_stock:
        stmt = stmt.where(InventoryItem.quantity <= InventoryItem.reorder_threshold, InventoryItem.is_active)
    if q:
        stmt = stmt.where(or_(InventoryItem.code.ilike(like(q)), InventoryItem.name.ilike(like(q))))
    rows, total = paginate(db, stmt.order_by(InventoryItem.code), p)
    return Page(items=[item_out(r) for r in rows], total=total, page=p.page, page_size=p.page_size)


@router.get("/inventory/{item_id}")
def get_item(item_id: uuid.UUID, ctx: StockViewer, db: DB) -> ItemOut:
    return item_out(get_or_404(db, InventoryItem, item_id, ctx.organization_id, "Inventory item"))


@router.post("/inventory", status_code=201)
def create_item(body: ItemIn, ctx: Admin, db: DB) -> ItemOut:
    obj = InventoryItem(organization_id=ctx.organization_id, quantity=0, **body.model_dump())
    created(db, ctx, obj, "inventory_item", list(ItemIn.model_fields))
    return item_out(obj)


@router.patch("/inventory/{item_id}")
def update_item(item_id: uuid.UUID, body: ItemPatch, ctx: Admin, db: DB) -> ItemOut:
    obj = get_or_404(db, InventoryItem, item_id, ctx.organization_id, "Inventory item")
    apply_patch(db, ctx, obj, body.model_dump(exclude_unset=True, exclude_none=True), "inventory_item")
    db.commit()
    return item_out(obj)


@router.post("/inventory/{item_id}/stock-additions")
def add_stock(item_id: uuid.UUID, body: StockAdditionIn, ctx: Admin, db: DB) -> ItemOut:
    get_or_404(db, InventoryItem, item_id, ctx.organization_id, "Inventory item")
    new_qty = db.scalar(
        update(InventoryItem)
        .where(InventoryItem.id == item_id, InventoryItem.organization_id == ctx.organization_id)
        .values(quantity=InventoryItem.quantity + body.quantity)
        .returning(InventoryItem.quantity)
    )
    db.add(
        InventoryMovement(
            organization_id=ctx.organization_id,
            item_id=item_id,
            delta=body.quantity,
            reason=body.reason,
            actor_id=ctx.user.id,
        )
    )
    audit(
        db,
        "inventory.stock_added",
        "inventory_item",
        item_id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={"quantity": new_qty, "added": body.quantity, "reason": body.reason},
    )
    db.commit()
    obj = db.get_one(InventoryItem, item_id)
    db.refresh(obj)
    return item_out(obj)
