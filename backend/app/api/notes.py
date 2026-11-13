import hashlib
import io
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.materials import CommandId
from app.config import settings
from app.deps import DB, Ctx, Member
from app.errors import AppError, not_found
from app.idempotency import idempotent
from app.lifecycle import STAFF, S, is_assigned_tech, request_or_404
from app.models import (
    Assignment,
    EvidenceFile,
    FileKind,
    NoteVisibility,
    Role,
    ServiceRequest,
    TechnicianProfile,
    User,
    WorkNote,
)
from app.security import audit

router = APIRouter(tags=["notes", "files"])

FORMATS = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
MAX_SIDE = 10_000
MAX_PIXELS = 40_000_000
MAX_INTAKE = 3
FILE_NS = uuid.UUID("0b8f7a52-3c1e-4c55-a0de-6d1c0d8f3e21")
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class NoteIn(BaseModel):
    client_command_id: CommandId
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
    visibility: NoteVisibility = NoteVisibility.PUBLIC
    attachment_ids: Annotated[list[uuid.UUID], Field(max_length=5)] = []
    assignment_id: uuid.UUID | None = Field(
        None, description="Assignment the client wrote this under (offline check)"
    )


class FileOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    note_id: uuid.UUID | None
    kind: FileKind
    original_name: str
    content_type: str
    size_bytes: int
    width: int
    height: int
    sha256: str
    uploaded_by: uuid.UUID | None
    created_at: datetime
    url: str


class NoteOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    visibility: NoteVisibility
    body: str
    client_command_id: str | None
    created_at: datetime
    attachments: list[FileOut]


def file_out(f: EvidenceFile) -> FileOut:
    return FileOut(
        id=f.id,
        request_id=f.request_id,
        note_id=f.note_id,
        kind=f.kind,
        original_name=f.original_name,
        content_type=f.content_type,
        size_bytes=f.size_bytes,
        width=f.width,
        height=f.height,
        sha256=f.sha256,
        uploaded_by=f.uploaded_by,
        created_at=f.created_at,
        url=f"/api/v1/files/{f.id}",
    )


def note_out(db: Session, n: WorkNote) -> NoteOut:
    files = db.scalars(
        select(EvidenceFile).where(EvidenceFile.note_id == n.id).order_by(EvidenceFile.created_at)
    )
    return NoteOut(
        id=n.id,
        request_id=n.request_id,
        author_id=n.author_id,
        author_name=db.get_one(User, n.author_id).full_name,
        visibility=n.visibility,
        body=n.body,
        client_command_id=n.client_command_id,
        created_at=n.created_at,
        attachments=[file_out(f) for f in files],
    )


def check_assignment(db: Session, ctx: Ctx, request_id: uuid.UUID, assignment_id: uuid.UUID | None) -> None:
    """Offline clients send the assignment they worked under; a no longer active one means a stale command."""
    if assignment_id is None or ctx.role != Role.TECHNICIAN:
        return
    a = db.scalar(
        select(Assignment)
        .join(TechnicianProfile, TechnicianProfile.id == Assignment.technician_id)
        .where(
            Assignment.id == assignment_id,
            Assignment.request_id == request_id,
            Assignment.organization_id == ctx.organization_id,
            TechnicianProfile.user_id == ctx.user.id,
        )
    )
    if a is None:
        raise not_found("Assignment")
    if not a.active:
        current = db.scalar(
            select(Assignment.id).where(Assignment.request_id == request_id, Assignment.active)
        )
        raise AppError(
            409,
            "assignment_changed",
            "The job was reassigned or unassigned since this was written",
            {"your_assignment_id": a.id, "assignment_status": a.status, "current_assignment_id": current},
        )


def can_contribute(db: Session, ctx: Ctx, req: ServiceRequest) -> None:
    if ctx.role in STAFF:
        return
    if ctx.role == Role.REQUESTER and req.requester_id == ctx.user.id:
        return
    if not is_assigned_tech(db, ctx, req.id):
        raise AppError(403, "forbidden", "Only the assigned technician can add notes or files")


def hidden_from(ctx: Ctx, db: Session, f: EvidenceFile) -> bool:
    if ctx.role != Role.REQUESTER or f.note_id is None:
        return False
    return db.get_one(WorkNote, f.note_id).visibility == NoteVisibility.INTERNAL


# Notes


@router.get("/requests/{request_id}/notes")
def list_notes(request_id: uuid.UUID, ctx: Member, db: DB) -> list[NoteOut]:
    req = request_or_404(db, ctx, request_id)
    stmt = select(WorkNote).where(WorkNote.request_id == req.id)
    if ctx.role == Role.REQUESTER:
        stmt = stmt.where(WorkNote.visibility == NoteVisibility.PUBLIC)
    return [note_out(db, n) for n in db.scalars(stmt.order_by(WorkNote.created_at, WorkNote.id).limit(500))]


def add_note(db: Session, ctx: Ctx, request_id: uuid.UUID, body: NoteIn) -> NoteOut:
    check_assignment(db, ctx, request_id, body.assignment_id)
    req = request_or_404(db, ctx, request_id)
    can_contribute(db, ctx, req)
    if ctx.role == Role.REQUESTER and body.visibility != NoteVisibility.PUBLIC:
        raise AppError(403, "forbidden", "Requesters can only add public notes")
    if req.status in (S.CLOSED, S.CANCELED):
        raise AppError(409, "invalid_state", f"Request is {req.status}")
    note = WorkNote(
        organization_id=ctx.organization_id,
        request_id=req.id,
        author_id=ctx.user.id,
        visibility=body.visibility,
        body=body.body,
        client_command_id=body.client_command_id,
    )
    db.add(note)
    db.flush()
    if body.attachment_ids:
        linked = db.execute(
            update(EvidenceFile)
            .where(
                EvidenceFile.id.in_(body.attachment_ids),
                EvidenceFile.request_id == req.id,
                EvidenceFile.kind == FileKind.NOTE,
                EvidenceFile.note_id.is_(None),
                EvidenceFile.uploaded_by == ctx.user.id,
            )
            .values(note_id=note.id)
            .returning(EvidenceFile.id)
        ).all()
        if len(linked) != len(set(body.attachment_ids)):
            raise AppError(
                422,
                "invalid_attachment",
                "Attachments must be your own unattached NOTE uploads",
                {"field": "attachment_ids"},
            )
    audit(
        db,
        "note.created",
        "work_note",
        note.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={
            "request_id": str(req.id),
            "visibility": body.visibility.value,
            "attachments": [str(a) for a in body.attachment_ids],
        },
    )
    db.refresh(note)
    return note_out(db, note)


@router.post("/requests/{request_id}/notes", status_code=201, response_model=NoteOut)
def create_note(request_id: uuid.UUID, body: NoteIn, ctx: Member, db: DB) -> JSONResponse:
    payload = {"request_id": str(request_id), **body.model_dump(mode="json", exclude={"client_command_id"})}
    return idempotent(
        db,
        ctx,
        "note.create",
        body.client_command_id,
        payload,
        lambda: add_note(db, ctx, request_id, body),
        status=201,
    )


# Files


def read_limited(upload: UploadFile) -> bytes:
    data = upload.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise AppError(413, "file_too_large", "Files are limited to 10 MiB")
    if not data:
        raise AppError(422, "empty_file", "File is empty")
    return data


def inspect_image(data: bytes) -> tuple[str, str, int, int]:
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt, (w, h) = im.format or "", im.size
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            im.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise AppError(422, "invalid_image", "File is not a valid JPEG, PNG or WebP image") from exc
    if fmt not in FORMATS:
        raise AppError(415, "unsupported_media_type", "Only JPEG, PNG and WebP images are accepted")
    if w > MAX_SIDE or h > MAX_SIDE or w * h > MAX_PIXELS:
        raise AppError(422, "image_too_large", f"Image dimensions must be at most {MAX_SIDE}px per side")
    content_type, ext = FORMATS[fmt]
    return content_type, ext, w, h


def safe_name(name: str | None) -> str:
    base = os.path.basename((name or "image").replace("\\", "/"))
    clean = "".join(c for c in base if c.isalnum() or c in "._- ")[:120].strip(" .")
    return clean or "image"


def store_file(
    db: Session,
    ctx: Ctx,
    request_id: uuid.UUID,
    kind: FileKind,
    command_id: str,
    assignment_id: uuid.UUID | None,
    data: bytes,
    name: str | None,
) -> FileOut:
    check_assignment(db, ctx, request_id, assignment_id)
    req = request_or_404(db, ctx, request_id)
    can_contribute(db, ctx, req)
    if kind == FileKind.COMPLETION and (not is_assigned_tech(db, ctx, req.id) or req.status != S.IN_PROGRESS):
        raise AppError(
            409, "invalid_state", "Completion images are uploaded by the assigned technician during work"
        )
    if kind == FileKind.INTAKE:
        if ctx.role == Role.TECHNICIAN or req.status not in (S.SUBMITTED, S.TRIAGED):
            raise AppError(409, "invalid_state", "Intake images can be added only before scheduling")
        count = (
            db.scalar(
                select(func.count())
                .select_from(EvidenceFile)
                .where(EvidenceFile.request_id == req.id, EvidenceFile.kind == FileKind.INTAKE)
            )
            or 0
        )
        if count >= MAX_INTAKE:
            raise AppError(409, "too_many_files", f"At most {MAX_INTAKE} intake images per request")
    if req.status in (S.CLOSED, S.CANCELED):
        raise AppError(409, "invalid_state", f"Request is {req.status}")
    content_type, ext, w, h = inspect_image(data)
    file_id = uuid.uuid5(FILE_NS, f"{ctx.organization_id}:{command_id}")
    storage_key = f"{ctx.organization_id}/{file_id}.{ext}"
    path = Path(settings.upload_dir) / storage_key
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    f = EvidenceFile(
        id=file_id,
        organization_id=ctx.organization_id,
        request_id=req.id,
        kind=kind,
        storage_key=storage_key,
        original_name=safe_name(name),
        content_type=content_type,
        size_bytes=len(data),
        width=w,
        height=h,
        sha256=hashlib.sha256(data).hexdigest(),
        uploaded_by=ctx.user.id,
    )
    db.add(f)
    db.flush()
    db.refresh(f)
    audit(
        db,
        "file.uploaded",
        "evidence_file",
        f.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={"request_id": str(req.id), "kind": kind.value, "size_bytes": len(data), "sha256": f.sha256},
    )
    return file_out(f)


@router.post("/requests/{request_id}/files", status_code=201, response_model=FileOut)
def upload_file(
    request_id: uuid.UUID,
    ctx: Member,
    db: DB,
    file: Annotated[UploadFile, File()],
    kind: Annotated[FileKind, Form()],
    client_command_id: Annotated[str, Form(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$")],
    assignment_id: Annotated[uuid.UUID | None, Form()] = None,
) -> JSONResponse:
    data = read_limited(file)
    payload = {"request_id": str(request_id), "kind": kind.value, "sha256": hashlib.sha256(data).hexdigest()}
    try:
        return idempotent(
            db,
            ctx,
            "file.upload",
            client_command_id,
            payload,
            lambda: store_file(
                db, ctx, request_id, kind, client_command_id, assignment_id, data, file.filename
            ),
            status=201,
        )
    except Exception:
        file_id = uuid.uuid5(FILE_NS, f"{ctx.organization_id}:{client_command_id}")
        if db.get(EvidenceFile, file_id) is None:
            for p in (Path(settings.upload_dir) / str(ctx.organization_id)).glob(f"{file_id}.*"):
                p.unlink(missing_ok=True)
        raise


@router.get("/requests/{request_id}/files")
def list_files(request_id: uuid.UUID, ctx: Member, db: DB) -> list[FileOut]:
    req = request_or_404(db, ctx, request_id)
    files = db.scalars(
        select(EvidenceFile)
        .where(EvidenceFile.request_id == req.id)
        .order_by(EvidenceFile.created_at)
        .limit(500)
    )
    return [file_out(f) for f in files if not hidden_from(ctx, db, f)]


@router.get("/files/{file_id}", response_class=FileResponse)
def download(file_id: uuid.UUID, ctx: Member, db: DB) -> FileResponse:
    f = db.get(EvidenceFile, file_id)
    if f is None or f.organization_id != ctx.organization_id:
        raise not_found("File")
    request_or_404(db, ctx, f.request_id)
    if hidden_from(ctx, db, f):
        raise not_found("File")
    path = Path(settings.upload_dir) / f.storage_key
    if not path.is_file():
        raise AppError(404, "file_missing", "File content is not available")
    return FileResponse(
        path,
        media_type=f.content_type,
        filename=f.original_name,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )
