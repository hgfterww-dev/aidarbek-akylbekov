import io
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import EvidenceFile, Role, WorkNote
from tests.conftest import login, make_user
from tests.test_lifecycle import W, act, assign, new_request, slot, world


@pytest.fixture(autouse=True)
def uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    return tmp_path


def image(fmt: str = "PNG", size: tuple[int, int] = (32, 24), color: str = "red") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


def upload(
    client: TestClient,
    h: dict[str, str],
    rid: str,
    kind: str,
    cmd: str,
    data: bytes | None = None,
    name: str = "photo.png",
    assignment_id: str | None = None,
) -> Any:
    form = {
        "kind": kind,
        "client_command_id": cmd,
        **({"assignment_id": assignment_id} if assignment_id else {}),
    }
    return client.post(
        f"/api/v1/requests/{rid}/files",
        headers=h,
        data=form,
        files={"file": (name, data if data is not None else image(), "image/png")},
    )


def note(client: TestClient, h: dict[str, str], rid: str, cmd: str, **kw: Any) -> Any:
    return client.post(
        f"/api/v1/requests/{rid}/notes",
        headers=h,
        json={"client_command_id": cmd, "body": "Replaced gasket, no leak now.", **kw},
    )


def in_progress(client: TestClient, w: W, hour: int) -> tuple[str, str]:
    rid = new_request(client, w)
    r = assign(client, w, rid, w.tech1, slot(hour=hour))
    act(client, w.t1, rid, "accept")
    act(client, w.t1, rid, "start")
    return rid, r.json()["assignment"]["id"]


def count(db: Session, model: Any, rid: str) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.request_id == rid)) or 0


def test_completion_via_api_and_download(client: TestClient, db: Session, uploads: Path) -> None:
    w = world(client, db)
    rid, _ = in_progress(client, w, 10)
    assert upload(client, w.requester, rid, "COMPLETION", "cmd-compl-0").status_code == 409
    data = image("JPEG")
    r = upload(client, w.t1, rid, "COMPLETION", "cmd-compl-1", data, name="../../etc/done.jpg")
    assert r.status_code == 201
    f = r.json()
    assert (f["content_type"], f["width"], f["height"], f["original_name"]) == (
        "image/jpeg",
        32,
        24,
        "done.jpg",
    )
    stored = db.get_one(EvidenceFile, f["id"])
    assert (uploads / stored.storage_key).is_file() and ".." not in stored.storage_key
    r = act(client, w.t1, rid, "complete", {"completion_note": "Replaced the leaking joint and tested."})
    assert r.json()["status"] == "COMPLETED"

    got = client.get(f["url"], headers=w.requester)
    assert got.status_code == 200 and got.content == data and got.headers["content-type"] == "image/jpeg"
    assert got.headers["x-content-type-options"] == "nosniff"
    assert client.get(f["url"], headers=w.foreign).status_code == 404
    assert client.get(f["url"]).status_code == 401
    other_user = make_user(db, (w.org, Role.REQUESTER))
    db.commit()
    other = login(client, other_user)
    assert client.get(f["url"], headers=other).status_code == 404


def test_offline_replay_creates_exactly_one(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid, assignment = in_progress(client, w, 11)
    data = image("WEBP")
    first = upload(client, w.t1, rid, "NOTE", "offline-file-1", data, assignment_id=assignment)
    again = upload(client, w.t1, rid, "NOTE", "offline-file-1", data, assignment_id=assignment)
    assert first.status_code == again.status_code == 201
    assert again.headers["Idempotent-Replay"] == "true" and again.json()["id"] == first.json()["id"]
    changed = upload(client, w.t1, rid, "NOTE", "offline-file-1", image("PNG"), assignment_id=assignment)
    assert changed.status_code == 409 and changed.json()["code"] == "idempotency_conflict"

    attach = [first.json()["id"]]
    n1 = note(client, w.t1, rid, "offline-note-1", attachment_ids=attach, assignment_id=assignment)
    n2 = note(client, w.t1, rid, "offline-note-1", attachment_ids=attach, assignment_id=assignment)
    assert n1.status_code == n2.status_code == 201 and n1.json() == n2.json()
    assert [a["id"] for a in n1.json()["attachments"]] == attach
    assert count(db, WorkNote, rid) == 1 and count(db, EvidenceFile, rid) == 1


def test_stale_offline_note_after_reassignment(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    old = assign(client, w, rid, w.tech1, slot(hour=12)).json()["assignment"]["id"]
    body = {
        "technician_id": str(w.tech3),
        "start_at": slot(hour=13)[0],
        "end_at": slot(hour=13)[1],
        "reason": "Swap",
    }
    new = act(client, w.dispatcher, rid, "reschedule", body).json()["assignment"]["id"]
    r = note(client, w.t1, rid, "stale-note-01", assignment_id=old)
    assert r.status_code == 409 and r.json()["code"] == "assignment_changed"
    assert r.json()["details"]["current_assignment_id"] == new
    assert note(client, w.t3, rid, "stale-note-02", assignment_id=old).status_code == 404
    assert note(client, w.t3, rid, "fresh-note-01", assignment_id=new).status_code == 201
    assert count(db, WorkNote, rid) == 1


def test_validation_and_limits(client: TestClient, db: Session, uploads: Path) -> None:
    w = world(client, db)
    rid = new_request(client, w, triage=False)
    r = upload(client, w.requester, rid, "INTAKE", "bad-image-1", b"not really an image", name="x.png")
    assert r.status_code == 422 and r.json()["code"] == "invalid_image"
    assert upload(client, w.requester, rid, "INTAKE", "bad-image-2", image("GIF")).status_code == 415
    big = upload(client, w.requester, rid, "INTAKE", "bad-image-3", b"\0" * (10 * 1024 * 1024 + 1))
    assert big.status_code == 413 and big.json()["code"] == "file_too_large"
    huge = upload(client, w.requester, rid, "INTAKE", "bad-image-4", b"\0" * (12 * 1024 * 1024))
    assert huge.status_code == 413 and huge.json()["code"] == "payload_too_large"
    r = upload(client, w.requester, rid, "INTAKE", "bad-image-5", image("PNG", (10_001, 1)))
    assert r.json()["code"] == "image_too_large"
    assert count(db, EvidenceFile, rid) == 0 and not any(uploads.rglob("*.*"))

    for i in range(3):
        assert upload(client, w.requester, rid, "INTAKE", f"intake-ok-{i}").status_code == 201
    assert upload(client, w.requester, rid, "INTAKE", "intake-ok-4").json()["code"] == "too_many_files"
    assert upload(client, w.t1, rid, "INTAKE", "intake-tech").status_code == 404
    assert upload(client, w.requester, rid, "OTHER", "bad-kind-01").status_code == 422


def test_note_visibility(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid, _ = in_progress(client, w, 14)
    secret = upload(client, w.dispatcher, rid, "NOTE", "secret-file-1").json()
    r = note(
        client,
        w.dispatcher,
        rid,
        "internal-n-1",
        visibility="INTERNAL",
        attachment_ids=[secret["id"]],
        body="Customer was rude, send two technicians next time.",
    )
    assert r.status_code == 201
    assert note(client, w.requester, rid, "req-internal", visibility="INTERNAL").status_code == 403
    assert note(client, w.requester, rid, "req-public-1").status_code == 201
    mine = upload(client, w.t1, rid, "NOTE", "tech-file-01").json()
    assert note(client, w.requester, rid, "steal-attach", attachment_ids=[mine["id"]]).status_code == 422

    seen = client.get(f"/api/v1/requests/{rid}/notes", headers=w.requester).json()
    assert [n["visibility"] for n in seen] == ["PUBLIC"]
    assert len(client.get(f"/api/v1/requests/{rid}/notes", headers=w.dispatcher).json()) == 2
    assert secret["id"] not in {
        f["id"] for f in client.get(f"/api/v1/requests/{rid}/files", headers=w.requester).json()
    }
    assert client.get(secret["url"], headers=w.requester).status_code == 404
    assert client.get(secret["url"], headers=w.t1).status_code == 200
    assert note(client, w.foreign, rid, "foreign-note1").status_code == 404
