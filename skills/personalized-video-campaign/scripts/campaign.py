#!/usr/bin/env python3
"""Run a LatentCast personalized video campaign through the public API, one step at a time.

Standard library only. The API key is read from the environment and is never printed, written
or put in an error message.

    export LATENTCAST_API_KEY=...            # made in the app: Manage org -> Developers
    python3 campaign.py check-key
    python3 campaign.py campaigns [--name TEXT]
    python3 campaign.py campaign CAMPAIGN_ID
    python3 campaign.py story CAMPAIGN_ID                    # what the video says, and which
                                                             # fields are spoken where
    python3 campaign.py presenters CAMPAIGN_ID               # who can present, who was asked
    python3 campaign.py invite CAMPAIGN_ID EMAIL [EMAIL ...] [--send]
    python3 campaign.py batches CAMPAIGN_ID
    python3 campaign.py waiting CAMPAIGN_ID                  # recipients that are in no batch yet
    python3 campaign.py add-recipients CAMPAIGN_ID ROWS.json [--send]
    python3 campaign.py create-batch CAMPAIGN_ID --rows ROW_ID,ROW_ID [--name NAME]
    python3 campaign.py start-check BATCH_ID
    python3 campaign.py start BATCH_ID [--yes]
    python3 campaign.py wait BATCH_ID [--minutes N]
    python3 campaign.py narratives BATCH_ID
    python3 campaign.py edit-narrative BATCH_ID NARRATIVE_ID --piece opening|context|closing
                                       (--text "..." | --restore)
    python3 campaign.py approve BATCH_ID [--yes]
    python3 campaign.py results BATCH_ID
    python3 campaign.py viewing-page BATCH_ID MEMBER_ID on|off

Four commands spend or commit and therefore do nothing final without their switch:
add-recipients checks the rows and sends nothing without --send (a recipient that was added cannot
be changed or removed through the API); invite says who would be asked and asks nobody without
--send (it opens a consent request in a person's account and can send them mail); start and
approve start production, which uses credits, and only describe what would start without --yes.

Every answer is printed as JSON on standard output. A refusal by the API is printed as the API's
own problem JSON and the exit code is 1; a mistake in the call or the setup exits with 2; `wait`
exits with 3 when the batch is still running at the end of its time.

LATENTCAST_API_URL points the script at another address than https://api.latentcast.com.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_URL = "https://api.latentcast.com"
POLL_SECONDS = 15
# A batch in one of these states changes only when a person does something.
RESTING = {"draft", "blocked", "awaiting_review", "paused", "stopped", "completed",
           "completed_with_failures"}


class Refused(Exception):
    """The API answered with a problem."""

    def __init__(self, status: int, problem: dict):
        super().__init__(problem.get("detail") or problem.get("title") or str(status))
        self.status, self.problem = status, problem


class Setup(Exception):
    """The call cannot be made as asked."""


def base_url() -> str:
    url = os.environ.get("LATENTCAST_API_URL", DEFAULT_URL).rstrip("/")
    parts = urllib.parse.urlsplit(url)
    local = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if parts.scheme != "https" and not (parts.scheme == "http" and local):
        raise Setup(
            "LATENTCAST_API_URL must be an https address. The key would travel in the clear.")
    return url


def api_key() -> str:
    key = os.environ.get("LATENTCAST_API_KEY", "").strip()
    if not key:
        raise Setup(
            "LATENTCAST_API_KEY is not set. Make a key in the app under Manage org -> Developers "
            "and export it in the shell; do not paste it into a conversation.")
    return key


def call(method: str, path: str, body=None, query: dict | None = None) -> dict:
    """One call. Retries a busy or unreachable API a few times; never retries a refusal."""
    url = base_url() + path
    given = {k: v for k, v in (query or {}).items() if v is not None}
    if given:
        url += "?" + urllib.parse.urlencode(given)
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Authorization": "Bearer " + api_key(), "Accept": "application/json",
               "User-Agent": "latentcast-skills/personalized-video-campaign"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    for attempt in range(4):
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                text = response.read().decode("utf-8")
                return json.loads(text) if text.strip() else {}
        except urllib.error.HTTPError as error:
            text = error.read().decode("utf-8", "replace")
            try:
                problem = json.loads(text)
            except ValueError:
                problem = {"status": error.code,
                           "title": "The API answered without a problem body."}
            if error.code in (429, 503) and attempt < 3:
                time.sleep(min(float(problem.get("retryAfterSeconds") or 5 * (attempt + 1)), 60))
                continue
            raise Refused(error.code, problem) from None
        except (urllib.error.URLError, TimeoutError) as error:
            # A read is safe to repeat. A write that got no answer may have arrived: say so.
            if method == "GET" and attempt < 3:
                time.sleep(3 * (attempt + 1))
                continue
            reason = getattr(error, "reason", error)
            raise Setup(
                f"No answer from {base_url()} ({reason}). "
                + ("" if method == "GET" else
                   "The call may still have arrived: read the state before sending it again.")
            ) from None
    raise Setup("The API stayed busy. Try again in a minute.")


def pages(path: str, query: dict | None = None) -> list:
    """Every item of a list that is answered in pages."""
    items, cursor = [], None
    while True:
        answer = call("GET", path, query={**(query or {}), "cursor": cursor})
        items.extend(answer.get("items", []))
        cursor = answer.get("nextCursor")
        if not cursor:
            return items


def show(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


# ---- reading -------------------------------------------------------------------------------

def check_key(_args) -> None:
    me = call("GET", "/v1/me")
    scopes = me.get("scopes", [])
    show({**me, "canWrite": "write" in scopes,
          "note": "This key can read and write." if "write" in scopes else
          "This key can only read: no recipients, batches or approvals. Planning a batch counts "
          "as a write too. A Read and write key is made in the app under Manage org -> "
          "Developers."})


def campaigns(args) -> None:
    found = pages("/v1/campaigns", {"mode": "batched"})
    if args.name:
        wanted = args.name.casefold()
        found = [c for c in found if wanted in c.get("name", "").casefold()]
    show({"items": found, "count": len(found)})


def campaign(args) -> None:
    show(call("GET", f"/v1/campaigns/{args.campaign_id}"))


def profile_of(campaign_id: str) -> tuple[dict, str]:
    """The campaign and the id of the profile it produces with."""
    target = call("GET", f"/v1/campaigns/{campaign_id}")
    profile_id = (target.get("profile") or {}).get("id")
    if not profile_id:
        raise Setup("This campaign has no personalization profile yet. A colleague completes its "
                    "setup in the app.")
    return target, profile_id


def spoken_fields(target: dict) -> dict:
    """Per part of the story, the fields whose value this campaign speaks there."""
    parts: dict = {}
    for field in target.get("fields", []):
        for part in field.get("usedIn") or []:
            parts.setdefault(part, []).append(field["key"])
    return parts


def story(args) -> None:
    target, profile_id = profile_of(args.campaign_id)
    told = call("GET", f"/v1/profiles/{profile_id}/story")
    show({"campaign": target.get("name"), **told, "fieldsSpokenIn": spoken_fields(target),
          "note": "A scene with part 'opening' or 'closing' is rewritten for each recipient from "
                  "the fields listed for it; a scene without a part is spoken as shown, to "
                  "everyone. addsContextScene: the campaign adds one scene about the recipient's "
                  "company. Every value you send is spoken as a fact inside this story, so it "
                  "has to fit what comes before and after it."})


def presenters(args) -> None:
    target, profile_id = profile_of(args.campaign_id)
    show({"campaign": target.get("name"),
          **call("GET", f"/v1/profiles/{profile_id}/presenters")})


def batches(args) -> None:
    show({"items": pages(f"/v1/campaigns/{args.campaign_id}/batches")})


def waiting(args) -> None:
    """The recipients that are in no batch yet, as the plan sees them. Changes nothing."""
    plan = call("POST", f"/v1/campaigns/{args.campaign_id}/batches/plan", {})
    rows = [row for batch in plan.get("batches", []) for row in batch.get("rowIds", [])]
    show({"recipientsInNoBatch": len(rows), "rowIds": rows, "warnings": plan.get("warnings", []),
          "note": "A batch made from a plan takes all of these unless they are left out. "
                  "create-batch takes only the rows you name."})


def start_check(args) -> None:
    show(call("GET", f"/v1/batches/{args.batch_id}/start-check"))


def narratives(args) -> None:
    show(call("GET", f"/v1/batches/{args.batch_id}/narratives"))


def results(args) -> None:
    batch = call("GET", f"/v1/batches/{args.batch_id}")
    show({"batch": batch, "members": pages(f"/v1/batches/{args.batch_id}/members")})


# ---- writing -------------------------------------------------------------------------------

# A cell that holds one of these is no value: the video would speak it.
PLACEHOLDERS = {"n/a", "na", "none", "null", "tbd", "todo", "unknown", "-", "--", "?", "x"}
LEGAL_FORMS = ("b.v.", "bv", "n.v.", "nv", "gmbh", "ag", "ltd", "ltd.", "limited", "inc",
               "inc.", "llc", "plc", "s.a.", "sa", "sarl", "s.r.l.", "srl", "ab", "as", "oy")
LONG_FOR_ONE_FACT = 240
# Facts about the recipient that are kept with them even when the campaign does nothing with them.
KEPT_WHEN_UNUSED = {"email", "titleRole", "industry", "country", "companyWebsite", "fullName",
                    "company", "repFirstName", "repLastName"}


def spoken_value_warnings(index: int, key: str, field: dict, value: str) -> list:
    """What is likely to sound wrong when this value is spoken in the video."""
    name = f"Recipient {index}: '{field.get('label', key)}' ({key})"
    where = " and ".join(field.get("usedIn") or [])
    found = []
    if value.casefold() in PLACEHOLDERS:
        found.append(f"{name} holds \"{value}\": the {where} would speak it. Leave the key out.")
        return found
    if "\n" in value or "\r" in value:
        found.append(f"{name} has line breaks: it is spoken as one fact in the {where}.")
    if len(value) > LONG_FOR_ONE_FACT:
        found.append(f"{name} is {len(value)} characters: long for one fact spoken in the "
                     f"{where}. Shorten it to the one fact that matters.")
    words = value.split()
    if key.startswith("personal_name_spoken") and len(words) > 2:
        found.append(f"{name} reads like a full name: the presenter says it aloud, usually the "
                     "first name only.")
    if key.startswith("company_name_spoken") and words and words[-1].casefold() in LEGAL_FORMS:
        found.append(f"{name} ends with a legal form (\"{words[-1]}\"): the presenter says it "
                     "aloud.")
    return found


def presenter_states(profile_id: str | None, rows: list) -> list:
    """For each presenter the rows name: whether they can present now, as the profile says."""
    named: dict = {}
    for row in rows:
        email = str(row.get("repEmail") or "").strip()
        if email:
            named[email.casefold()] = (email, named.get(email.casefold(), (email, 0))[1] + 1)
    if not named or not profile_id:
        return []
    try:
        known = call("GET", f"/v1/profiles/{profile_id}/presenters")
    except Refused as refused:
        if refused.status == 404:
            return []
        raise
    if not known.get("presenterPersonalized", True):
        return []
    by_email = {p.get("email", "").casefold(): p for p in known.get("items", [])}
    states = []
    for folded, (email, count) in named.items():
        seen = by_email.get(folded)
        if seen is None:
            states.append({"email": email, "recipients": count, "canPresent": False,
                           "inviteState": "not_invited",
                           "note": "Not a presenter of this profile yet. Adding the recipients "
                                   "names them; they then have to be asked for consent."})
        else:
            states.append({"email": email, "recipients": count,
                           **{k: seen[k] for k in ("name", "canPresent", "reason", "inviteState",
                                                   "invitedAt") if k in seen}})
    return states


def add_recipients(args) -> None:
    try:
        with open(args.rows_file, encoding="utf-8") as handle:
            rows = json.load(handle)
    except (OSError, ValueError) as error:
        raise Setup(f"Cannot read {args.rows_file} as JSON: {error}") from None
    if isinstance(rows, dict):
        rows = rows.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise Setup("The rows file holds a JSON list of recipients, one object each.")
    if len(rows) > 1000:
        raise Setup("At most 1,000 recipients per call. Split the file.")

    target = call("GET", f"/v1/campaigns/{args.campaign_id}")
    if target.get("mode") != "batched":
        raise Setup("This campaign takes one recipient per request, not batches. "
                    "This skill runs batched campaigns only.")
    if not target.get("canvasId"):
        raise Setup("This campaign has no canvas yet. A colleague completes its setup in the app.")
    fields = {f["key"]: f for f in target.get("fields", [])}
    problems, notes, warnings, unused = [], [], [], []
    ids = [str(r.get("recipientId", "")).strip() for r in rows]
    for index, row in enumerate(rows, 1):
        unknown = sorted(k for k in row if k not in fields)
        if unknown:
            problems.append(
                f"Recipient {index}: no such field on this campaign: {', '.join(unknown)}")
        for key, field in fields.items():
            value = str(row.get(key) or "").strip()
            if value:
                if field.get("usedIn"):
                    warnings.extend(spoken_value_warnings(index, key, field, value))
                elif field.get("requirement") == "optional" and key not in KEPT_WHEN_UNUSED:
                    unused.append(f"Recipient {index}: '{field.get('label', key)}' ({key}) is "
                                  "not used by this campaign. Leave the key out.")
                continue
            if field.get("requirement") == "required":
                problems.append(
                    f"Recipient {index}: '{field.get('label', key)}' ({key}) is required; "
                    "without it the recipient is not produced")
            elif field.get("requirement") == "expected":
                notes.append(f"Recipient {index}: '{field.get('label', key)}' ({key}) is empty; "
                             "that part of the video is left out for them")
    doubles = sorted({i for i in ids if i and ids.count(i) > 1})
    if doubles:
        problems.append("The same recipientId more than once: " + ", ".join(doubles))

    report = {"campaign": target.get("name"), "recipients": len(rows), "problems": problems,
              "leftOut": notes, "warnings": warnings, "notUsed": unused,
              "spokenIn": spoken_fields(target)}
    if problems:
        show({**report, "sent": False, "note": "Nothing was sent. Put the problems right first."})
        sys.exit(2)
    if not args.send:
        states = presenter_states((target.get("profile") or {}).get("id"), rows)
        waiting_for = [p["email"] for p in states if not p.get("canPresent")]
        show({**report, "presenters": states, "sent": False,
              "note": "Nothing was sent. A recipient that is added cannot be changed or removed "
                      "through the API, only in the app. Show the person how their columns were "
                      "matched, what is left out and every warning, ask, and end your turn. "
                      "--send comes in a later turn, after their answer."
                      + (" These presenters cannot present yet, so a batch with their recipients "
                         "will not start until they can: " + ", ".join(waiting_for) + "."
                         if waiting_for else "")})
        return
    added = call("POST", f"/v1/canvases/{target['canvasId']}/rows", {"rows": rows})
    not_ready = added.get("presentersNotReady", [])
    show({**report, "sent": True, "rows": added.get("rows", []),
          "rowIds": [r["id"] for r in added.get("rows", [])],
          "presentersNotReady": not_ready,
          "note": "Keep the rowIds: create-batch takes exactly these."
                  + (" Some presenters of these recipients cannot present yet. A batch with "
                     "their recipients will not start until they can. Tell the person who, and "
                     "why; `invite` asks the ones whose inviteState is not_invited, after the "
                     "person's yes." if not_ready else "")})


def invite(args) -> None:
    """Ask presenters for consent. Without --send: who would be asked, and nothing is sent."""
    target, profile_id = profile_of(args.campaign_id)
    emails = list(dict.fromkeys(e.strip() for e in args.emails if e.strip()))
    if not args.send:
        known = call("GET", f"/v1/profiles/{profile_id}/presenters")
        by_email = {p.get("email", "").casefold(): p for p in known.get("items", [])}
        states = []
        for email in emails:
            seen = by_email.get(email.casefold())
            if seen is None:
                states.append({"email": email, "wouldBeAsked": False,
                               "note": "No recipient of this campaign names this address as "
                                       "its presenter. Add the recipients first."})
            else:
                states.append({"email": email,
                               **{k: seen[k] for k in ("name", "canPresent", "reason",
                                                       "inviteState", "invitedAt") if k in seen},
                               "wouldBeAsked": seen.get("inviteState") == "not_invited"
                               and not seen.get("canPresent")})
        show({"campaign": target.get("name"), "presenters": states, "sent": False,
              "note": "Nobody was asked. The invite opens a consent request in the presenter's "
                      "LatentCast account; someone without an account gets one and is invited "
                      "by e-mail, in the organization's name. An organization's keys can ask at "
                      "most 20 new presenters a day. Tell the person who would be asked, ask, "
                      "and end your turn. --send comes in a later turn, after their answer."})
        return
    answer = call("POST", f"/v1/profiles/{profile_id}/presenters/invite", {"emails": emails})
    show({"campaign": target.get("name"), **answer, "sent": True,
          "note": "Consent is the presenter's own act and comes when they get to it. `presenters` shows "
                  "when they can present; start the batch after that."})


def create_batch(args) -> None:
    """A draft batch with exactly the named rows, however many others are waiting."""
    mine = [r.strip() for r in args.rows.split(",") if r.strip()]
    if not mine:
        raise Setup("--rows takes the row ids that add-recipients answered, separated by commas.")
    path = f"/v1/campaigns/{args.campaign_id}/batches/plan"
    everything = call("POST", path, {})
    planned = [row for batch in everything.get("batches", []) for row in batch.get("rowIds", [])]
    missing = [r for r in mine if r not in planned]
    if missing:
        raise Setup("These rows are not waiting for a batch (unknown id, or in a batch already): "
                    + ", ".join(missing))
    others = [r for r in planned if r not in mine]
    plan = call("POST", path, {"excludeRowIds": others}) if others else everything
    chosen = [row for batch in plan.get("batches", []) for row in batch.get("rowIds", [])]
    if sorted(chosen) != sorted(mine):
        raise Setup("The plan does not hold exactly the named rows. Nothing was created.")
    drafts = plan["batches"]
    if args.name and len(drafts) == 1:
        drafts[0]["name"] = args.name
    created = call("POST", f"/v1/campaigns/{args.campaign_id}/batches/bulk", {
        "basedOnBatchCount": plan["basedOnBatchCount"],
        "firstBatchNumber": plan["firstBatchNumber"],
        "batches": [{"name": b["name"], "rowIds": b["rowIds"]} for b in drafts]})
    show({"batches": created.get("items", []), "recipients": len(mine),
          "leftWaiting": len(others), "warnings": plan.get("warnings", []),
          "note": "Created as a draft: nothing is produced until start."})


def describe(batch: dict, target: dict, check: dict | None) -> dict:
    return {"batch": batch.get("name"), "batchId": batch.get("id"), "status": batch.get("status"),
            "campaign": target.get("name"), "recipients": batch.get("recipientCount"),
            "reviewGate": target.get("reviewGate"), "producesUntil": target.get("producesUntil"),
            **({"canStart": check.get("canStart"), "blockers": check.get("blockers", [])}
               if check is not None else {})}


def start(args) -> None:
    batch = call("GET", f"/v1/batches/{args.batch_id}")
    target = call("GET", f"/v1/campaigns/{batch['campaignId']}")
    check = call("GET", f"/v1/batches/{args.batch_id}/start-check")
    facts = describe(batch, target, check)
    if not check.get("canStart"):
        show({**facts, "started": False,
              "note": "The batch would not start. Explain each blocker; do not send the start. "
                      "`presenters` shows each presenter's state; one who was never asked for "
                      "consent can be asked with `invite`, after the person's yes."})
        sys.exit(1)
    if not args.yes:
        gate = ("Its narratives are written first and then wait for approval; no video is made "
                "before that." if target.get("reviewGate") else
                "Videos are produced straight away, without a review of the narratives.")
        show({**facts, "started": False,
              "note": f"Nothing was started. Starting uses the organization's credits. {gate} "
                      "Ask the person with these facts and end your turn. --yes comes in a later "
                      "turn, after their answer."})
        return
    show({**facts, "started": True, "answer": call("POST", f"/v1/batches/{args.batch_id}/run")})


def approve(args) -> None:
    batch = call("GET", f"/v1/batches/{args.batch_id}")
    target = call("GET", f"/v1/campaigns/{batch['campaignId']}")
    facts = describe(batch, target, None)
    if batch.get("status") != "awaiting_review":
        show({**facts, "approved": False,
              "note": "This batch does not wait for approval of its narratives."})
        sys.exit(1)
    if not args.yes:
        show({**facts, "approved": False,
              "note": "Nothing was approved. Approving releases production with the narratives as "
                      "they read now, and uses credits. Show the narratives, ask, and end your "
                      "turn. --yes comes in a later turn, after the person's answer."})
        return
    show({**facts, "approved": True,
          "answer": call("POST", f"/v1/batches/{args.batch_id}/approve-narratives")})


def edit_narrative(args) -> None:
    if bool(args.restore) == (args.text is not None):
        raise Setup("Give either --text with the new text or --restore, not both.")
    body = {"piece": args.piece, **({"restore": True} if args.restore else {"text": args.text})}
    show(call("PATCH", f"/v1/batches/{args.batch_id}/narratives/{args.narrative_id}", body))


def viewing_page(args) -> None:
    action = "activate" if args.state == "on" else "deactivate"
    show(call("POST",
              f"/v1/batches/{args.batch_id}/members/{args.member_id}/viewing-page/{action}"))


def wait(args) -> None:
    """Read the batch every 15 seconds until it rests, and print each change once."""
    deadline = time.monotonic() + args.minutes * 60
    last = None
    while True:
        batch = call("GET", f"/v1/batches/{args.batch_id}")
        seen = (batch.get("status"), json.dumps(batch.get("counts"), sort_keys=True),
                batch.get("holdingForCredits"))
        if seen != last:
            print(json.dumps({"at": time.strftime("%H:%M:%S"), "status": batch.get("status"),
                              "counts": batch.get("counts"),
                              "holdingForCredits": batch.get("holdingForCredits", False)}),
                  flush=True)
            last = seen
        if batch.get("holdingForCredits"):
            show({"waiting": False, "status": batch.get("status"),
                  "note": "Production rests: the organization's credits do not cover the next "
                          "step. Nothing is lost; it goes on once credits are added in the app."})
            return
        if batch.get("status") in RESTING:
            show({"waiting": False, "status": batch.get("status")})
            return
        if time.monotonic() >= deadline:
            show({"waiting": True, "status": batch.get("status"),
                  "note": f"Still running after {args.minutes} minutes. Run wait again."})
            sys.exit(3)
        time.sleep(POLL_SECONDS)


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = top.add_subparsers(dest="command", required=True)

    def add(name, function, *arguments):
        command = sub.add_parser(name)
        for flags, options in arguments:
            command.add_argument(*flags, **options)
        command.set_defaults(function=function)

    campaign_id = (("campaign_id",), {"metavar": "CAMPAIGN_ID"})
    batch_id = (("batch_id",), {"metavar": "BATCH_ID"})
    yes = (("--yes",), {"action": "store_true"})
    add("check-key", check_key)
    add("campaigns", campaigns, (("--name",), {}))
    add("campaign", campaign, campaign_id)
    add("story", story, campaign_id)
    add("presenters", presenters, campaign_id)
    add("invite", invite, campaign_id, (("emails",), {"metavar": "EMAIL", "nargs": "+"}),
        (("--send",), {"action": "store_true"}))
    add("batches", batches, campaign_id)
    add("waiting", waiting, campaign_id)
    add("add-recipients", add_recipients, campaign_id, (("rows_file",), {"metavar": "ROWS.json"}),
        (("--send",), {"action": "store_true"}))
    add("create-batch", create_batch, campaign_id, (("--rows",), {"required": True}),
        (("--name",), {}))
    add("start-check", start_check, batch_id)
    add("start", start, batch_id, yes)
    add("wait", wait, batch_id, (("--minutes",), {"type": int, "default": 30}))
    add("narratives", narratives, batch_id)
    add("edit-narrative", edit_narrative, batch_id,
        (("narrative_id",), {"metavar": "NARRATIVE_ID"}),
        (("--piece",), {"required": True, "choices": ["opening", "context", "closing"]}),
        (("--text",), {}), (("--restore",), {"action": "store_true"}))
    add("approve", approve, batch_id, yes)
    add("results", results, batch_id)
    add("viewing-page", viewing_page, batch_id, (("member_id",), {"metavar": "MEMBER_ID"}),
        (("state",), {"choices": ["on", "off"]}))
    return top


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        args.function(args)
    except Refused as refused:
        show(refused.problem)
        return 1
    except Setup as problem:
        print(str(problem), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
