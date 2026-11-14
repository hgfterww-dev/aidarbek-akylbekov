"""Development-only race simulation against a running, seeded API (SEED-06). Fires truly parallel HTTP requests
and checks that the database-level guards hold:

1. two overlapping assignments for the same technician -> exactly one succeeds, the other gets 409;
2. two material consumptions that together exceed stock -> exactly one succeeds, stock never goes negative;
3. the same note command sent five times at once -> one note on the server.

Each run creates its own requests and inventory item, so it can be repeated. Exits non-zero on a violation.
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
import uuid

API = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"
PASSWORD = "FixFlow-demo-2026"


def call(method, path, token=None, body=None, headers=None):
    h = {"Accept": "application/json", **(headers or {})}
    data = None
    if token:
        h["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.status, json.loads(res.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def ok(method, path, token=None, body=None, expect=(200, 201)):
    status, out = call(method, path, token, body)
    if status not in expect:
        sys.exit(f"FAIL setup {method} {path}: {status} {out}")
    return out


def parallel(*fns):
    barrier = threading.Barrier(len(fns))
    results = [None] * len(fns)

    def run(i, fn):
        barrier.wait()
        results[i] = fn()

    threads = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(fns)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def login(user):
    body = {"email": f"{user}@demo.fixflow.test", "password": PASSWORD, "client": "mobile"}
    return ok("POST", "/auth/login", body=body)["token"]


def main():
    req_t, disp_t, tech_t, admin_t = (login(u) for u in ("req1.bfs", "dispatcher.bfs", "tech1.bfs", "admin.bfs"))
    cat = next(c for c in ok("GET", "/categories", req_t) if c["name"] == "Plumbing")
    prop = ok("GET", "/properties?page_size=1", req_t)["items"][0]

    def new_request(title):
        body = {
            "title": title,
            "description": "Created by scripts/simulate-concurrency.sh for a race test.",
            "category_id": cat["id"],
            "property_id": prop["id"],
            "priority": "NORMAL",
        }
        rid = ok("POST", "/requests", req_t, body)["id"]
        ok("POST", f"/requests/{rid}/triage", disp_t)
        return rid

    # 1. Double booking.
    a, b = new_request("Race test: booking A"), new_request("Race test: booking B")
    slots = ok("GET", f"/requests/{a}/suggestions?days=31&limit=20", disp_t)
    slot = next((s for s in slots if s["technician_name"] == "Azamat Plumber"), None)
    if slot is None:
        sys.exit("FAIL no free slot for tech1.bfs in the next 31 days")
    body = {"technician_id": slot["technician_id"], "start_at": slot["start_at"], "end_at": slot["end_at"]}
    results = parallel(*(lambda rid=rid: call("POST", f"/requests/{rid}/assign", disp_t, body) for rid in (a, b)))
    codes = sorted(s for s, _ in results)
    if codes != [200, 409]:
        sys.exit(f"FAIL double booking: expected one 200 and one 409, got {results}")
    winner = a if results[0][0] == 200 else b
    print(f"ok  overlapping assignments in parallel -> 200 + 409 {[o['code'] for s, o in results if s == 409][0]}")

    # 2. Inventory race on the winning (now in-progress) job.
    ok("POST", f"/requests/{winner}/accept", tech_t)
    ok("POST", f"/requests/{winner}/start", tech_t)
    code = f"RACE-{uuid.uuid4().hex[:8]}"
    item = ok("POST", "/inventory", admin_t, {"code": code, "name": "Race test valve", "unit": "pcs", "unit_price": 1000})
    ok("POST", f"/inventory/{item['id']}/stock-additions", admin_t, {"quantity": 3, "reason": "Race test stock"})
    results = parallel(
        *(
            lambda: call(
                "POST",
                f"/requests/{winner}/materials",
                tech_t,
                {"client_command_id": f"race-{uuid.uuid4()}", "item_id": item["id"], "quantity": 2},
            )
            for _ in range(2)
        )
    )
    codes = sorted(s for s, _ in results)
    stock = ok("GET", f"/inventory/{item['id']}", admin_t)["quantity"]
    if codes != [201, 409] or stock != 1:
        sys.exit(f"FAIL inventory race: codes {codes}, remaining stock {stock} (expected 201+409 and 1)")
    print("ok  two parallel consumptions of 2 from stock 3 -> 201 + 409 insufficient_stock, stock 1")

    # 3. Same offline note replayed five times at once.
    cmd = f"race-note-{uuid.uuid4()}"
    note = {"client_command_id": cmd, "body": "Race test: replayed offline note", "visibility": "INTERNAL"}
    results = parallel(*(lambda: call("POST", f"/requests/{winner}/notes", tech_t, note) for _ in range(5)))
    ids = {o["id"] for s, o in results if s == 201}
    stored = [n for n in ok("GET", f"/requests/{winner}/notes", tech_t) if n["client_command_id"] == cmd]
    if len(ids) != 1 or len(stored) != 1 or any(s != 201 for s, _ in results):
        sys.exit(f"FAIL note replay: responses {[s for s, _ in results]}, stored {len(stored)}")
    print("ok  five parallel deliveries of one note command -> one note")
    print("CONCURRENCY SIMULATION PASSED")


if __name__ == "__main__":
    main()
