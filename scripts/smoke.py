"""Smoke test of a running, seeded FixFlow API through real HTTP. Exits non-zero on any unexpected result.

Creates one new request per run (requester -> dispatcher -> technician -> requester closes) and checks expected
denials: 401 without a session, 404 for another organization, 409 for an invalid transition and an idempotency
key reused with a different payload.
"""

import base64
import json
import os
import sys
import urllib.error
import urllib.request
import uuid

API = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"
PASSWORD = "FixFlow-demo-2026"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="
)


def call(method, path, token=None, body=None, headers=None, expect=200, raw=None, ctype=None):
    h = {"Accept": "application/json", **(headers or {})}
    data = raw
    if token:
        h["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    if ctype:
        h["Content-Type"] = ctype
    req = urllib.request.Request(API + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            status, payload = res.status, res.read()
    except urllib.error.HTTPError as e:
        status, payload = e.code, e.read()
    out = json.loads(payload) if payload else None
    if status != expect:
        sys.exit(f"FAIL {method} {path}: expected {expect}, got {status}: {out}")
    return out


def login(user):
    body = {"email": f"{user}@demo.fixflow.test", "password": PASSWORD, "client": "mobile"}
    return call("POST", "/auth/login", body=body)["token"]


def step(text):
    print(f"ok  {text}")


def main():
    call("GET", "/health/live")
    call("GET", "/health/ready")
    step("health live/ready")

    err = call("GET", "/requests", expect=401)
    assert err["code"] == "unauthorized", err
    step("401 without a session, error body {code, message, details}")

    req_t, disp_t, tech_t = login("req1.bfs"), login("dispatcher.bfs"), login("tech1.bfs")
    cat = next(c for c in call("GET", "/categories", req_t) if c["name"] == "Plumbing")
    prop = call("GET", "/properties?page_size=1", req_t)["items"][0]
    req = call(
        "POST",
        "/requests",
        req_t,
        {
            "title": "Smoke test: dripping tap",
            "description": "Automated smoke test request created by scripts/smoke.sh.",
            "category_id": cat["id"],
            "property_id": prop["id"],
            "priority": "HIGH",
        },
        expect=201,
    )
    rid = req["id"]
    step(f"requester created request #{req['number']} (SUBMITTED)")

    other = login("req4.osh")
    call("GET", f"/requests/{rid}", other, expect=404)
    step("other organization gets 404 for the request")

    call("POST", f"/requests/{rid}/triage", disp_t)
    slots = call("GET", f"/requests/{rid}/suggestions?days=31&limit=20", disp_t)
    slot = next((s for s in slots if s["technician_name"] == "Azamat Plumber"), None)
    if slot is None:
        sys.exit(f"FAIL no free slot for tech1.bfs in 31 days: {slots}")
    assign = {"technician_id": slot["technician_id"], "start_at": slot["start_at"], "end_at": slot["end_at"]}
    key = f"smoke-{uuid.uuid4()}"
    call("POST", f"/requests/{rid}/assign", disp_t, assign, headers={"Idempotency-Key": key})
    replay = call("POST", f"/requests/{rid}/assign", disp_t, assign, headers={"Idempotency-Key": key})
    assert replay["status"] == "SCHEDULED", replay
    conflict = call(
        "POST",
        f"/requests/{rid}/assign",
        disp_t,
        {**assign, "reason": "different payload"},
        headers={"Idempotency-Key": key},
        expect=409,
    )
    assert conflict["code"] == "idempotency_conflict", conflict
    step("dispatcher triaged and assigned; identical replay ok, changed payload -> 409 idempotency_conflict")

    call("POST", f"/requests/{rid}/accept", tech_t)
    bad = call("POST", f"/requests/{rid}/accept", tech_t, expect=409)
    step(f"technician accepted; second accept -> 409 {bad['code']}")
    call("POST", f"/requests/{rid}/start", tech_t)

    boundary = uuid.uuid4().hex
    parts = []
    for name, value in (("kind", "COMPLETION"), ("client_command_id", f"smoke-{uuid.uuid4()}")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="done.png"\r\n'
        "Content-Type: image/png\r\n\r\n".encode()
        + PNG
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    call(
        "POST",
        f"/requests/{rid}/files",
        tech_t,
        raw=b"".join(parts),
        ctype=f"multipart/form-data; boundary={boundary}",
        expect=201,
    )
    call("POST", f"/requests/{rid}/complete", tech_t, {"completion_note": "Replaced the tap cartridge, no leaks."})
    step("technician started, uploaded a completion image and completed")

    closed = call("POST", f"/requests/{rid}/close", req_t)
    assert closed["status"] == "CLOSED", closed
    step("requester closed the request")
    print("SMOKE PASSED")


if __name__ == "__main__":
    main()
