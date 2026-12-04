"""Weekly read-only count of preview letters sent, replies, opt-outs and payments, written to COUNTS by
rename. Run from the previews checkout; the last line is the ROUTINE-STATUS."""

import importlib.util
import json
import os
import stat
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

COUNTS = "~/routine-logs/letter-count.json"
WEEKS = 12
# The report shows nothing older than this: a week's run plus two days' slack.
STALE_DAYS = 9
NONE_LINE = "letter counts: none this week"
# The counts file is about 2 KB; anything far bigger is some other file.
MOST_BYTES = 64 * 1024
MOST_CHARS = 200
HOUSTON = ZoneInfo("America/Chicago")
PAGE = 1000
# A bound on any one read's pages, so a fault upstream cannot loop for ever.
MOST_PAGES = 200
IDS_AT_ONCE = 100


def routine():
    """scripts/services/letters/LetterService.py, loaded the way the pipeline loads it."""
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    spec = importlib.util.spec_from_file_location("routine", os.path.join(root, "scripts", "services", "letters", "LetterService.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_all(db, path):
    rows = []
    for page in range(MOST_PAGES):
        got = db.rest("GET", f"{path}&limit={PAGE}&offset={page * PAGE}") or []
        rows += got
        if len(got) < PAGE:
            return rows
    raise RuntimeError(f"{path.split('?')[0]} has more than {MOST_PAGES * PAGE} rows")


def tally(rows):
    return {"sent": len(rows), "replies": sum(row["replied"] for row in rows),
            "opt_outs": sum(row["opted_out"] for row in rows), "paid": sum(row["paid"] for row in rows)}


def payments(db):
    """Earliest paid_at for each buyer email. The Stripe webhook writes one projects row per
    paid build and carries no prospect id, so a letter is matched to a payment by email."""
    paid = {}
    for row in read_all(db, "projects?select=id,email,paid_at,created_at&order=id"):
        email = (row.get("email") or "").strip().lower()
        at = db.instant(row.get("paid_at") or row.get("created_at"))
        if email and at and (email not in paid or at < paid[email]):
            paid[email] = at
    return paid


def count(db, now):
    start = (now.astimezone(HOUSTON) - timedelta(weeks=WEEKS - 1)).date()
    start -= timedelta(days=start.weekday())
    since = datetime(start.year, start.month, start.day, tzinfo=HOUSTON).astimezone(timezone.utc)
    sites = read_all(db, "preview_sites?select=id,prospect_id,sent_at"
                         f"&channel=eq.email&sent_at=gte.{since.isoformat().replace('+00:00', 'Z')}&order=id")
    ids = sorted({str(site["prospect_id"]) for site in sites if site.get("prospect_id")})
    prospects = {}
    for at in range(0, len(ids), IDS_AT_ONCE):
        run = ",".join(ids[at:at + IDS_AT_ONCE])
        for row in read_all(db, f"outreach_prospects?select=id,stage,replied_at,email&id=in.({run})&order=id"):
            prospects[str(row["id"])] = row
    paid_at = payments(db)
    rows = []
    for site in sites:
        sent = db.instant(site["sent_at"])
        prospect = prospects.get(str(site.get("prospect_id"))) or {}
        replied = db.instant(prospect.get("replied_at"))
        wrote = bool(replied and replied >= sent)
        # A link unsubscribe sets only the stage, with no time, so it counts in the
        # window of the letter; an unsubscribe can only follow contact.
        opted_out = prospect.get("stage") == "unsubscribed"
        bought = paid_at.get((prospect.get("email") or "").strip().lower())
        rows.append({"replied": wrote and not opted_out, "opted_out": opted_out,
                     "paid": bool(bought and bought >= sent)})
    return {"written_at": now.isoformat(), "weeks_counted": WEEKS, "total": tally(rows)}


def write(found, path=None):
    path = os.path.expanduser(path or COUNTS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = f"{path}.new"
    with open(new, "w") as handle:
        json.dump(found, handle, indent=1)
    os.replace(new, path)


def line(path=None, now=None):
    """The report's one line from the counts file, or NONE_LINE when the file
    is missing, stale or unreadable. Never raises."""
    try:
        path = os.path.expanduser(path or COUNTS)
        # Only a small regular file: a pipe would hang the report, a huge file eat memory.
        info = os.stat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MOST_BYTES:
            return NONE_LINE
        handle = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            data = os.read(handle, MOST_BYTES + 1)
        finally:
            os.close(handle)
        if len(data) > MOST_BYTES:
            return NONE_LINE
        found = json.loads(data)
        age = (now or datetime.now(timezone.utc)) - datetime.fromisoformat(found["written_at"])
        if not timedelta(0) <= age <= timedelta(days=STALE_DAYS):
            return NONE_LINE
        total = found["total"]
        paid = "not recorded" if total["paid"] is None else int(total["paid"])
        text = (f"letters {int(found['weeks_counted'])} wk: sent {int(total['sent'])}, "
                f"replies {int(total['replies'])}, opt-outs {int(total['opt_outs'])}, paid {paid}")
        return text if len(text) <= MOST_CHARS else NONE_LINE
    except Exception:
        return NONE_LINE


def main():
    db = routine()
    try:
        found = count(db, datetime.now(timezone.utc))
    except (SystemExit, OSError, RuntimeError, ValueError) as error:
        print(f"ROUTINE-STATUS: attention the letter counts could not be read: {str(error)[:200]}")
        return
    write(found)
    print(line())
    print("ROUTINE-STATUS: ok")


if __name__ == "__main__":
    main()
