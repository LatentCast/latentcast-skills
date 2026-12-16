"""The campaign script against a stand-in for the API on the local machine.

What these guard is the script's promises to the person whose credits it spends: nothing is added,
started or approved without its switch; a batch holds exactly the named rows; the key is never
printed; and a refusal reaches the assistant as the API said it.
"""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "skills" / "personalized-video-campaign" / "scripts" / "campaign.py"
EXAMPLE = REPO / "skills" / "personalized-video-campaign" / "assets" / "recipients.example.json"
KEY = "lc_test_this-must-never-be-printed"

FIELDS = [
    {"key": "recipientId", "label": "Recipient ID", "requirement": "required"},
    {"key": "repEmail", "label": "Presenter Email", "requirement": "required"},
    {"key": "triggering_event", "label": "Triggering Event", "requirement": "expected"},
    {"key": "fullName", "label": "Full Name", "requirement": "expected"},
    {"key": "country", "label": "Country", "requirement": "optional"},
]


class Api:
    """A small, stateful stand-in. Each test sets what it needs and reads `calls` afterwards."""

    def __init__(self):
        self.calls = []                 # (method, path, body)
        self.scopes = ["read", "write"]
        self.review_gate = False
        self.mode = "batched"
        self.blockers = []
        self.batch_status = ["draft"]   # successive answers of GET batch; the last one repeats
        self.unbatched = ["row-old-1", "row-old-2"]
        self.fail_once = {}             # path -> status to answer once
        self.url = ""

    def answer(self, method, path, body):
        self.calls.append((method, path, body))
        if path in self.fail_once:
            status = self.fail_once.pop(path)
            return status, {"status": status, "code": "SERVICE_UNAVAILABLE", "retryAfterSeconds": 0}
        if path == "/v1/me":
            return 200, {"organization": {"id": "org", "name": "Northwind"}, "scopes": self.scopes,
                         "key": {"id": "k", "name": "test"}}
        if "write" not in self.scopes and method != "GET":
            return 403, {"status": 403, "code": "INSUFFICIENT_SCOPE",
                         "detail": 'This call needs the "write" scope.', "requestId": "r1"}
        if path.startswith("/v1/campaigns?"):
            page_two = "cursor=next" in path
            items = ([{"id": "c2", "name": "Follow-up, spring", "mode": "batched"}] if page_two else
                     [{"id": "c1", "name": "Follow-up, winter", "mode": "batched"}])
            return 200, {"items": items, **({} if page_two else {"nextCursor": "next"})}
        if path == "/v1/campaigns/c1":
            return 200, {"id": "c1", "name": "Follow-up, winter", "mode": self.mode,
                         "status": "active", "canvasId": "cv1", "reviewGate": self.review_gate,
                         "producesUntil": "viewing_pages", "fields": FIELDS}
        if path == "/v1/canvases/cv1/rows":
            ids = [f"row-new-{n}" for n, _ in enumerate(body["rows"], 1)]
            self.unbatched += ids
            return 201, {"rows": [{"id": i, "recipientId": r["recipientId"]}
                                  for i, r in zip(ids, body["rows"], strict=True)]}
        if path == "/v1/campaigns/c1/batches/plan":
            rows = [r for r in self.unbatched if r not in (body or {}).get("excludeRowIds", [])]
            return 200, {"basedOnBatchCount": 3, "firstBatchNumber": 4, "warnings": [],
                         "batches": [{"name": "Batch 4", "number": 4, "rowIds": rows,
                                      "recipientCount": len(rows)}] if rows else []}
        if path == "/v1/campaigns/c1/batches/bulk":
            return 201, {"items": [{"id": "b1", "name": b["name"], "status": "draft",
                                    "recipientCount": len(b["rowIds"])} for b in body["batches"]]}
        if path == "/v1/batches/b1/start-check":
            return 200, {"batchId": "b1", "canStart": not self.blockers, "blockers": self.blockers}
        if path == "/v1/batches/b1":
            later = len(self.batch_status) > 1
            status = self.batch_status.pop(0) if later else self.batch_status[0]
            return 200, {"id": "b1", "name": "Batch 4", "campaignId": "c1", "status": status,
                         "recipientCount": 2, "holdingForCredits": False,
                         "counts": {"queued": 0, "producing": 2, "ready": 0}}
        if path in ("/v1/batches/b1/run", "/v1/batches/b1/approve-narratives"):
            return 200, {"id": "b1", "status": "running"}
        if path == "/v1/batches/b1/members":
            return 200, {"items": [{"id": "m1", "recipientId": "crm-10482", "status": "ready"}]}
        if path == "/v1/batches/b1/narratives/n1":
            return 200, {"id": "n1", "pieces": [{"piece": body["piece"], "edited": True}]}
        return 404, {"status": 404, "code": "NOT_FOUND", "detail": "No such address."}


@pytest.fixture
def api():
    state = Api()

    class Handler(BaseHTTPRequestHandler):
        def handle_one(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            assert self.headers.get("Authorization") == "Bearer " + KEY
            status, answer = state.answer(self.command, self.path, json.loads(raw) if raw else None)
            data = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = handle_one

        def log_message(self, format, *args):  # noqa: A002
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    yield state
    server.shutdown()


def run(api, *args, env=None):
    environment = {**os.environ, "LATENTCAST_API_URL": api.url, "LATENTCAST_API_KEY": KEY,
                   **(env or {})}
    done = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          env=environment, timeout=60)
    assert KEY not in done.stdout and KEY not in done.stderr, "the key was printed"
    return done


def out(done):
    return json.loads(done.stdout)


def writes(api):
    return [(m, p) for m, p, _ in api.calls if m != "GET" and not p.endswith("/batches/plan")]


# --- the key and the address ----------------------------------------------

def test_a_read_key_is_named_as_one(api):
    api.scopes = ["read"]
    answer = out(run(api, "check-key"))
    assert answer["canWrite"] is False
    assert "Read and write" in answer["note"]


def test_no_key_stops_before_any_call(api):
    done = run(api, "check-key", env={"LATENTCAST_API_KEY": ""})
    assert done.returncode == 2
    assert "LATENTCAST_API_KEY" in done.stderr and "Manage org" in done.stderr
    assert api.calls == []


@pytest.mark.parametrize("address", ["http://api.latentcast.example", "ftp://localhost"])
def test_the_key_never_travels_in_the_clear(api, address):
    done = run(api, "check-key", env={"LATENTCAST_API_URL": address})
    assert done.returncode == 2 and "https" in done.stderr
    assert api.calls == []


# --- reading ---------------------------------------------------------------

def test_campaigns_follows_every_page_and_filters_by_name(api):
    assert out(run(api, "campaigns"))["count"] == 2
    found = out(run(api, "campaigns", "--name", "SPRING"))["items"]
    assert [c["id"] for c in found] == ["c2"]


def test_a_refusal_is_passed_through_as_the_api_said_it(api):
    done = run(api, "campaign", "nope")
    assert done.returncode == 1
    assert out(done)["code"] == "NOT_FOUND"


def test_a_busy_api_is_tried_again(api):
    api.fail_once["/v1/me"] = 503
    done = run(api, "check-key")
    assert done.returncode == 0
    assert [p for _, p, _ in api.calls] == ["/v1/me", "/v1/me"]


# --- adding recipients -----------------------------------------------------

def rows_file(tmp_path, rows):
    path = tmp_path / "rows.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return str(path)


GOOD = [{"recipientId": "crm-1", "repEmail": "dana@northwind.example",
         "triggering_event": "A new hub.", "fullName": "Avery Lindholm"},
        {"recipientId": "crm-2", "repEmail": "dana@northwind.example",
         "fullName": "Noor Castellan"}]


def test_recipients_are_checked_and_not_sent_without_the_switch(api, tmp_path):
    answer = out(run(api, "add-recipients", "c1", rows_file(tmp_path, GOOD)))
    assert answer["sent"] is False and answer["problems"] == []
    assert any("Triggering Event" in line and "Recipient 2" in line for line in answer["leftOut"])
    assert writes(api) == []


def test_recipients_are_sent_with_the_switch_and_their_row_ids_come_back(api, tmp_path):
    answer = out(run(api, "add-recipients", "c1", rows_file(tmp_path, GOOD), "--send"))
    assert answer["sent"] is True and answer["rowIds"] == ["row-new-1", "row-new-2"]
    assert writes(api) == [("POST", "/v1/canvases/cv1/rows")]


@pytest.mark.parametrize("rows,expected", [
    ([{"recipientId": "crm-1"}], "Presenter Email"),
    ([{"recipientId": "crm-1", "repEmail": "d@n.example", "favourite_colour": "blue"}],
     "favourite_colour"),
    ([{"recipientId": "crm-1", "repEmail": "d@n.example"},
      {"recipientId": "crm-1", "repEmail": "d@n.example"}], "more than once"),
])
def test_a_file_with_a_problem_is_never_sent_even_with_the_switch(api, tmp_path, rows, expected):
    done = run(api, "add-recipients", "c1", rows_file(tmp_path, rows), "--send")
    assert done.returncode == 2
    assert any(expected in problem for problem in out(done)["problems"])
    assert writes(api) == []


def test_a_campaign_that_takes_no_batches_is_refused(api, tmp_path):
    api.mode = "triggered"
    done = run(api, "add-recipients", "c1", rows_file(tmp_path, GOOD), "--send")
    assert done.returncode == 2 and "batch" in done.stderr
    assert writes(api) == []


def test_the_shipped_example_parses_as_a_rows_file():
    rows = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert isinstance(rows, list) and all(r["recipientId"] and r["repEmail"] for r in rows)


# --- the batch holds exactly the named rows --------------------------------

def test_a_batch_leaves_out_every_recipient_that_was_not_named(api):
    api.unbatched += ["row-new-1", "row-new-2"]
    answer = out(run(api, "create-batch", "c1", "--rows", "row-new-1,row-new-2", "--name", "Mine"))
    assert answer["recipients"] == 2 and answer["leftWaiting"] == 2
    created = [b for _, p, b in api.calls if p.endswith("/batches/bulk")][0]
    assert created["batches"] == [{"name": "Mine", "rowIds": ["row-new-1", "row-new-2"]}]
    assert created["basedOnBatchCount"] == 3 and created["firstBatchNumber"] == 4


def test_a_row_that_is_not_waiting_creates_nothing(api):
    done = run(api, "create-batch", "c1", "--rows", "row-in-another-batch")
    assert done.returncode == 2 and "row-in-another-batch" in done.stderr
    assert writes(api) == []


def test_waiting_lists_the_recipients_in_no_batch(api):
    answer = out(run(api, "waiting", "c1"))
    assert answer["recipientsInNoBatch"] == 2 and answer["rowIds"] == ["row-old-1", "row-old-2"]


# --- starting and approving ------------------------------------------------

def test_start_without_the_switch_describes_and_starts_nothing(api):
    answer = out(run(api, "start", "b1"))
    assert answer["started"] is False and answer["canStart"] is True
    assert answer["recipients"] == 2 and "credits" in answer["note"]
    assert "straight away" in answer["note"]
    assert writes(api) == []


def test_start_says_when_the_narratives_wait_for_approval_first(api):
    api.review_gate = True
    assert "wait for approval" in out(run(api, "start", "b1"))["note"]


def test_start_with_the_switch_starts(api):
    assert out(run(api, "start", "b1", "--yes"))["started"] is True
    assert writes(api) == [("POST", "/v1/batches/b1/run")]


def test_a_blocked_batch_is_not_started_even_with_the_switch(api):
    api.blockers = [{"code": "presenter_not_ready", "detail": "jonas has not given consent.",
                     "presenter": {"reason": "consent_missing", "recipientCount": 1}}]
    done = run(api, "start", "b1", "--yes")
    assert done.returncode == 1
    assert out(done)["blockers"][0]["presenter"]["reason"] == "consent_missing"
    assert writes(api) == []


def test_approve_needs_the_switch_and_a_batch_that_waits_for_it(api):
    api.batch_status = ["awaiting_review"]
    assert out(run(api, "approve", "b1"))["approved"] is False
    assert writes(api) == []
    assert out(run(api, "approve", "b1", "--yes"))["approved"] is True
    assert writes(api) == [("POST", "/v1/batches/b1/approve-narratives")]

    api.calls.clear()
    api.batch_status = ["running"]
    done = run(api, "approve", "b1", "--yes")
    assert done.returncode == 1 and writes(api) == []


def test_a_read_key_cannot_slip_a_write_through(api):
    api.scopes = ["read"]
    done = run(api, "create-batch", "c1", "--rows", "row-old-1")
    assert done.returncode == 1 and out(done)["code"] == "INSUFFICIENT_SCOPE"


# --- narratives, results, waiting ------------------------------------------

def test_a_narrative_change_takes_text_or_restore_and_not_both(api):
    done = run(api, "edit-narrative", "b1", "n1", "--piece", "opening")
    assert done.returncode == 2 and api.calls == []
    done = run(api, "edit-narrative", "b1", "n1", "--piece", "opening", "--text", "x", "--restore")
    assert done.returncode == 2 and api.calls == []

    run(api, "edit-narrative", "b1", "n1", "--piece", "closing", "--text", "See you soon.")
    run(api, "edit-narrative", "b1", "n1", "--piece", "closing", "--restore")
    assert [b for _, _, b in api.calls] == [{"piece": "closing", "text": "See you soon."},
                                           {"piece": "closing", "restore": True}]


def test_results_carry_the_batch_and_its_members(api):
    answer = out(run(api, "results", "b1"))
    assert answer["batch"]["id"] == "b1" and answer["members"][0]["recipientId"] == "crm-10482"


def test_wait_ends_when_the_batch_rests(api):
    api.batch_status = ["awaiting_review"]
    done = run(api, "wait", "b1")
    assert done.returncode == 0
    lines = done.stdout.strip().splitlines()
    assert json.loads(lines[0])["status"] == "awaiting_review"


def test_wait_says_when_time_is_up_and_the_batch_still_runs(api):
    api.batch_status = ["running"]
    done = run(api, "wait", "b1", "--minutes", "0")
    assert done.returncode == 3 and "Still running" in done.stdout
