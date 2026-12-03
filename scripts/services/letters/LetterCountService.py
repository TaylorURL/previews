"""What came back from the preview letters, counted once a week.

    ~/bin/with-credential.py supabase-service-role-sunday=SUPABASE_SERVICE_ROLE_KEY \\
      -- python3 -m scripts.services.letters.LetterCountService

Run from the previews checkout. It only reads. For each week of sending in the
last WEEKS weeks, and for all of them together, it counts the first preview
letters sent by email, the people who wrote back (opt-outs counted apart), the
payments, and payments per 100 letters, split again by letter version and by
layout family. The answer replaces COUNTS by rename, so the file never grows,
and the morning previews report shows one line of it (line()).

Where each count comes from:
  letters   preview_sites.sent_at, channel email
  replies   outreach_prospects.replied_at after the letter went; the watcher
            stamps it for a person's reply or an opt-out, never an auto-reply,
            and an opt-out has stage "unsubscribed"
  payments  leads.bought_at after the letter went, on a lead whose source_ref
            is the prospect's id or whose email is the prospect's email. The
            Stripe webhook stamps it by email. proposals.paid_at is not used:
            a proposal names its client in free text and no prospect.

The last line is the routine's status: `ROUTINE-STATUS: ok`, or `attention`
with why when the database could not be read, in which case the old file is
left as it was and goes stale. It exits 0 unless it crashed.
"""

import importlib.util
import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

COUNTS = "~/routine-logs/letter-count.json"
WEEKS = 12
# The report shows nothing older than this: a week's run plus two days' slack.
STALE_DAYS = 9
NONE_LINE = "letter counts: none this week"
# The counts file is about 2 KB; anything far bigger is not ours.
MOST_BYTES = 64 * 1024
MOST_CHARS = 200
HOUSTON = ZoneInfo("America/Chicago")
PAGE = 1000
# A bound on any one read's pages, so a fault upstream cannot loop for ever.
MOST_PAGES = 200
IDS_AT_ONCE = 100


def routine():
    """scripts/routine.py, loaded the way the pipeline loads it."""
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    spec = importlib.util.spec_from_file_location("routine", os.path.join(root, "scripts", "routine.py"))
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


def week_of(moment):
    year, week, _ = moment.astimezone(HOUSTON).isocalendar()
    return f"{year}-W{week:02d}"


def tally(rows):
    sent = len(rows)
    paid = sum(row["paid"] for row in rows)
    return {"sent": sent, "replies": sum(row["replied"] for row in rows),
            "opt_outs": sum(row["opted_out"] for row in rows), "paid": paid,
            "per_100": round(paid * 100 / sent, 1) if sent else 0.0}


def split(rows, key):
    groups = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    return {name: tally(group) for name, group in sorted(groups.items())}


def count(db, now):
    start = (now.astimezone(HOUSTON) - timedelta(weeks=WEEKS - 1)).date()
    start -= timedelta(days=start.weekday())
    since = datetime(start.year, start.month, start.day, tzinfo=HOUSTON).astimezone(timezone.utc)
    sites = read_all(db, "preview_sites?select=id,prospect_id,industry,sent_at,version:letter->version"
                         f"&channel=eq.email&sent_at=gte.{since.isoformat().replace('+00:00', 'Z')}&order=id")
    ids = sorted({str(site["prospect_id"]) for site in sites if site.get("prospect_id")})
    prospects = {}
    for at in range(0, len(ids), IDS_AT_ONCE):
        run = ",".join(ids[at:at + IDS_AT_ONCE])
        for row in read_all(db, f"outreach_prospects?select=id,email,stage,replied_at&id=in.({run})&order=id"):
            prospects[str(row["id"])] = row
    bought = read_all(db, "leads?select=source_ref,email,bought_at&bought_at=not.is.null&order=id")
    by_ref, by_email = {}, {}
    for lead in bought:
        when = db.instant(lead["bought_at"])
        if lead.get("source_ref"):
            ref = str(lead["source_ref"])
            by_ref[ref] = min(when, by_ref.get(ref, when))
        if lead.get("email"):
            email = lead["email"].strip().lower()
            by_email[email] = min(when, by_email.get(email, when))

    rows = []
    for site in sites:
        sent = db.instant(site["sent_at"])
        prospect = prospects.get(str(site.get("prospect_id"))) or {}
        replied = db.instant(prospect.get("replied_at"))
        wrote = bool(replied and replied >= sent)
        opted_out = wrote and prospect.get("stage") == "unsubscribed"
        payments = [by_ref.get(str(prospect["id"])) if prospect.get("id") else None, by_email.get((prospect.get("email") or "").strip().lower())]
        rows.append({"week": week_of(sent), "version": str(site.get("version") or "older"),
                     "industry": site.get("industry") or "unknown", "replied": wrote and not opted_out,
                     "opted_out": opted_out, "paid": any(when and when >= sent for when in payments)})

    weeks = [week_of(datetime(start.year, start.month, start.day, 12, tzinfo=HOUSTON) + timedelta(weeks=n))
             for n in range(WEEKS)]
    return {"written_at": now.isoformat(), "weeks_counted": WEEKS, "since": start.isoformat(),
            "total": tally(rows),
            "weeks": [dict(week=week, **tally([row for row in rows if row["week"] == week])) for week in weeks],
            "by_version": split(rows, "version"), "by_industry": split(rows, "industry")}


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
        text = (f"letters {int(found['weeks_counted'])} wk: sent {int(total['sent'])}, replies {int(total['replies'])}, "
                f"paid {int(total['paid'])}, per 100: {float(total['per_100']):g}")
        return text if len(text) <= MOST_CHARS and "nan" not in text and "inf" not in text else NONE_LINE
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
