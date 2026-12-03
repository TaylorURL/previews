#!/usr/bin/env python3
"""The database and mail half of the preview routine.

Everything here talks to Supabase with the service-role key and to the
taylorurl.com send endpoint with the scheduler secret. Neither is read from a
file: run every command under with-credential so both arrive in the
environment and nowhere else.

    ~/.claude/tools/with-credential.py \
      supabase-service-role-sunday=SUPABASE_SERVICE_ROLE_KEY \
      taylorurl-cron-secret=CRON_SECRET \
      -- scripts/services/letters/LetterService.py <command> ...

Commands:
    candidates [N]                 the businesses owed a preview by text,
                                   while few of their sites wait, then every
                                   prospect whose third letter (the preview)
                                   is due, oldest due first, as JSON; N caps
                                   the list for a look, and the routine
                                   passes none
    waiting                        how many prospects are due a site now
    skip PROSPECT_ID REASON        record that no site can be built for this
                                   business, so it stops being offered; a
                                   missing logo is refused as a reason
    register SLUG PROSPECT_ID LETTER_JSON
                                   file the preview and its letter; the
                                   industry and name come from the prospect,
                                   and a prospect with no address is filed to
                                   go by text.
                                   Refused until the review has passed the
                                   site as its brand file stands
                                   (python3 -m scripts.services.previews.PreviewReviewService SLUG)
    live SLUG                      exit 0 when SLUG.taylorurl.com serves the
                                   business's own page
    shot SLUG                      capture the live preview at desktop and
                                   phone size, compose one image, store it and
                                   file its address on the preview, so the
                                   letter can show the site
    send SLUG                      send the first letter, or the first
                                   text, through /api/outreach/previews
    sent-today                     how many preview letters went out today,
                                   less any a catch-up held
    texts-today                    how many texts the text line sent today
    backlog                        the letters of live sites waiting to go,
                                   what the mailbox has sent in its best
                                   recent day, and whether that is enough
                                   waiting that nothing new is built, as JSON;
                                   exits 3 when it is
"""

import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

SUPABASE = "https://gujgtjqqurildqurpffh.supabase.co"
SEND = "https://www.taylorurl.com/api/outreach/previews"
# How many times a Supabase call the network dropped is asked again, and
# the pause before the first of those, grown by one step each time.
REST_TRIES = 4
REST_PAUSE = 3
# The most text previews built ahead of the text line: sites wait for it to
# open, and a draft built months before its text goes is a draft gone stale.
TEXT_BACKLOG = 40
# How far ahead of the mailbox the letters' sites are built: this many of its
# best recent days. The mailbox's room grows as its addresses warm up, so the
# best day of the last week is what it can send, and a site built further
# ahead than that only waits, spending its build before it can be any use.
BACKLOG_DAYS = 2
BACKLOG_LOOKBACK = 7
# Never less than this, so a mailbox that has sent nothing yet still has sites
# waiting for its first day.
BACKLOG_FLOOR = 30
INDUSTRY = {
    "plumber": "plumbing",
    "barber shop": "barber",
    "real estate agency": "realestate",
    "roofing contractor": "roofing",
    "HVAC contractor": "hvac",
    "electrician": "hvac",
    "flooring contractor": "flooring",
    "hair salon": "salon",
    "fitness": "fitness",
    "printing": "printing",
    "auto repair": "autorepair",
    "insurance agency": "professional",
    "accountant": "professional",
    "title company": "professional",
    "law firm": "professional",
    "dentist": "health",
    "chiropractor": "health",
    "pool service": "hvac",
    "landscaping": "outdoor",
    "painting contractor": "outdoor",
    "concrete contractor": "outdoor",
    "pest control": "hvac",
    "fencing contractor": "outdoor",
    "tree service": "outdoor",
    "welding": "industrial",
    "machine shop": "industrial",
    "industrial contractor": "industrial",
    "marine services": "industrial",
    "towing service": "hvac",
    "storage": "hvac",
    "restaurant": "restaurant",
    "youth sports": "recreation",
    "go kart track": "recreation",
}


def templates():
    """The templates this checkout can draw, by the name a brand file uses."""
    folder = os.path.join(HERE, "..", "..", "..", "src", "views", "templates")
    return {name for name in os.listdir(folder) if os.path.isdir(os.path.join(folder, name))}


def key():
    value = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not value:
        sys.exit("SUPABASE_SERVICE_ROLE_KEY is not set; run under with-credential.py")
    return value


def rest(method, path, body=None, prefer=None, repeatable=False):
    """One Supabase REST call, asked again after a pause when the network drops
    it: the Pi's link blinks a few times a day, and a run that treated one
    blink as an answer stopped the whole pipeline until the next firing.

    What may be asked again is the question, not the write. A failure raised
    before the request was delivered - DNS, the connection, the TLS handshake -
    reached nothing, so any call is safe to repeat. A failure while the answer
    was coming back leaves it unknown whether the server acted, so only a call
    that is the same asked twice is repeated: every GET, and a write the caller
    marks repeatable because it sets fixed values or merges on a conflict.
    Anything still failing after that is the run's failure and is raised, so a
    link that is really down is reported rather than passed over.
    """
    headers = {
        "apikey": key(),
        "Authorization": f"Bearer {key()}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    data = json.dumps(body).encode() if body is not None else None
    repeatable = repeatable or method in ("GET", "HEAD")
    for attempt in range(REST_TRIES):
        request = urllib.request.Request(f"{SUPABASE}/rest/v1/{path}", data=data, method=method, headers=headers)
        last = None
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                text = response.read().decode()
                return json.loads(text) if text else None
        except urllib.error.HTTPError as error:
            said = error.read().decode()
            try:
                said = json.loads(said).get("message") or said
            except ValueError:
                pass
            # The message, not the failing row: the row is long enough that the
            # last slice a run keeps never reaches the reason.
            sys.exit(f"{method} {path}: {error.code} {said[:400]}")
        except urllib.error.URLError as error:
            # Raised by urllib before the request was sent, so nothing was
            # delivered and the call may be repeated whatever its method is.
            last = error.reason
        except (TimeoutError, http.client.HTTPException, OSError) as error:
            # The request went out and the answer did not come back whole.
            if not repeatable:
                sys.exit(f"{method} {path}: {error} after the request was sent; it may have been applied")
            last = error
        if attempt == REST_TRIES - 1:
            sys.exit(f"{method} {path}: the network failed {REST_TRIES} times, last {last}")
        print(f"{method} {path}: {last}; asking again in {REST_PAUSE * (attempt + 1)}s", file=sys.stderr, flush=True)
        time.sleep(REST_PAUSE * (attempt + 1))


def due():
    # Only businesses a template exists for: the database knows every trade the
    # studio may build for, and this checkout knows which ones it can build yet.
    # The database hands back the whole list, oldest due first, so whatever one
    # run cannot reach is at the head of the next run's list.
    ready = templates()
    # The businesses the studio can only text go first, but only as many as
    # keep TEXT_BACKLOG sites waiting on the text line, so the letters behind
    # them wait on a handful of builds and never on the whole list. The
    # professional and health templates show the business's address, which
    # none of these has, so they never draw one.
    rows = []
    backlog = len(rest("GET", "preview_sites?select=id,outreach_prospects!inner(preview_skipped_at)"
                              "&channel=eq.text&sent_at=is.null"
                              "&outreach_prospects.preview_skipped_at=is.null") or [])
    if backlog < TEXT_BACKLOG:
        texts = [row for row in rest("POST", "rpc/preview_text_candidates", {}, repeatable=True) or []
                 if row["industry"] in ready and row["industry"] not in ("professional", "health") and not row.get("parked_at")]
        rows += texts[:TEXT_BACKLOG - backlog]
    rows += [dict(row, channel="email") for row in rest("POST", "rpc/preview_candidates", {}, repeatable=True) or []]
    return [row for row in rows if row["industry"] in ready]


def candidates(limit):
    rows = due()
    print(json.dumps(rows if limit is None else rows[:limit], indent=2))


def waiting():
    print(len(due()))


def skip(prospect_id, reason):
    reason = " ".join(reason.split())[:300]
    if not reason:
        sys.exit("say why no site can be built")
    # A missing or unusable logo is never a reason: the draft is built with the
    # business's name set in type where the logo goes.
    if re.search(r"\b(logo|wordmark|word mark)", reason, re.I):
        sys.exit("a missing logo is not a reason to skip: build the draft with the name set in type for the logo")
    found = rest("GET", f"outreach_prospects?id=eq.{prospect_id}&select=id,name")
    if not found:
        sys.exit(f"no prospect {prospect_id}")
    at = datetime.now(timezone.utc).isoformat()
    rest(
        "PATCH",
        f"outreach_prospects?id=eq.{prospect_id}",
        {"preview_skipped_at": at, "preview_skip_reason": reason},
        prefer="return=minimal",
        repeatable=True,
    )
    print(f"skipped {found[0]['name']}: {reason}")


def reviewed(slug):
    """Whether the review passed this site as its brand file now stands: the
    stamp PreviewReviewService.py writes names the brand file it looked at, and says the
    preview was found clearly better than the business's own website."""
    root = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    try:
        with open(os.path.join(root, ".autobuild", f"{slug}.review.json")) as handle:
            mark = json.load(handle)
        with open(os.path.join(root, "src", "brands", f"{slug}.json"), "rb") as handle:
            now = hashlib.sha256(handle.read()).hexdigest()
    except (OSError, ValueError):
        return False
    return (bool(mark.get("ok")) and mark.get("brand") == now
            and (mark.get("versus") or {}).get("verdict") == "pass")


def register(slug, prospect_id, letter_path):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        sys.exit(f"{slug} is not a valid subdomain label")
    # No letter may point at a preview the review has not passed.
    if not reviewed(slug):
        sys.exit(f"the review has not passed {slug} as it stands, or found it not clearly better than the "
                 f"business's own website: run npm run build, then python3 -m scripts.services.previews.PreviewReviewService {slug}")
    with open(letter_path) as handle:
        letter = json.load(handle)
    if not letter.get("subject") or len(letter.get("paragraphs") or []) < 2:
        sys.exit("the letter needs a subject and at least two paragraphs")
    if not any("{url}" in p for p in letter["paragraphs"]):
        sys.exit("the letter never gives the preview's address; write {url} where it goes")
    found = rest("GET", f"outreach_prospects?id=eq.{prospect_id}&select=id,name,trade,email")
    if not found:
        sys.exit(f"no prospect {prospect_id}")
    prospect = found[0]
    industry = INDUSTRY.get(prospect["trade"])
    if not industry:
        sys.exit(f"no template for the trade {prospect['trade']}")
    row = {
        "slug": slug,
        "industry": industry,
        "prospect_id": prospect_id,
        "name": prospect["name"],
        "business": {"source": "src/brands/" + slug + ".json"},
        "letter": letter,
        # A business with no address on file is sent its preview by text.
        "channel": "email" if prospect.get("email") else "text",
    }
    rest("POST", "preview_sites?on_conflict=slug", row, prefer="resolution=merge-duplicates,return=minimal",
         repeatable=True)
    print(f"registered {slug} for {prospect['name']}{'' if prospect.get('email') else ', to go by text'}")


def live(slug):
    url = f"https://{slug}.taylorurl.com/"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "preview-routine"}), timeout=30) as response:
            page = response.read().decode(errors="replace")
            status = response.status
    except urllib.error.HTTPError as error:
        sys.exit(f"{url} answered {error.code}")
    except urllib.error.URLError as error:
        sys.exit(f"{url} did not answer: {error.reason}")
    if status != 200 or f"__SLUG__ = {json.dumps(slug)}" not in page:
        sys.exit(f"{url} answered {status} without this preview's page")
    print(f"{url} is live")


BUCKET = "preview-shots"
HERE = os.path.dirname(os.path.abspath(__file__))


def compose(desktop_path, phone_path, out_path):
    """One picture of the site: the desktop page, with the phone page standing
    in front of its lower right corner, the way a person would show it off."""
    from PIL import Image, ImageDraw, ImageFilter

    width, height, pad = 1200, 760, 40
    canvas = Image.new("RGB", (width, height), (238, 240, 243))

    desktop = Image.open(desktop_path).convert("RGB")
    desk_w = width - pad * 2 - 140
    desktop = desktop.resize((desk_w, round(desktop.height * desk_w / desktop.width)), Image.LANCZOS)
    frame = Image.new("RGB", (desktop.width, desktop.height + 28), (255, 255, 255))
    bar = ImageDraw.Draw(frame)
    for i, colour in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        bar.ellipse((14 + i * 18, 9, 24 + i * 18, 19), fill=colour)
    frame.paste(desktop, (0, 28))
    shadow = Image.new("RGBA", (frame.width + 60, frame.height + 60), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((30, 36, frame.width + 30, frame.height + 36), 14, fill=(0, 0, 0, 60))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas.paste(shadow, (pad - 30, pad - 30), shadow)
    mask = Image.new("L", frame.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, frame.width - 1, frame.height - 1), 10, fill=255)
    canvas.paste(frame, (pad, pad), mask)

    phone = Image.open(phone_path).convert("RGB")
    phone_h = height - pad * 2 - 40
    phone = phone.resize((round(phone.width * phone_h / phone.height), phone_h), Image.LANCZOS)
    bezel = 9
    body = Image.new("RGB", (phone.width + bezel * 2, phone.height + bezel * 2), (17, 17, 20))
    screen_mask = Image.new("L", phone.size, 0)
    ImageDraw.Draw(screen_mask).rounded_rectangle((0, 0, phone.width - 1, phone.height - 1), 26, fill=255)
    body.paste(phone, (bezel, bezel), screen_mask)
    body_mask = Image.new("L", body.size, 0)
    ImageDraw.Draw(body_mask).rounded_rectangle((0, 0, body.width - 1, body.height - 1), 34, fill=255)
    x, y = width - pad - body.width, height - pad - body.height + 10
    shadow = Image.new("RGBA", (body.width + 80, body.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((40, 48, body.width + 40, body.height + 48), 34, fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas.paste(shadow, (x - 40, y - 40), shadow)
    canvas.paste(body, (x, y), body_mask)

    canvas.save(out_path, "JPEG", quality=84, optimize=True, progressive=True)


def shot(slug):
    found = rest("GET", f"preview_sites?slug=eq.{slug}&select=id")
    if not found:
        sys.exit(f"{slug} is not registered; register it before taking its picture")
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(["node", os.path.join(HERE, "LetterShotService.mjs"), slug, work], check=True)
        out = os.path.join(work, f"{slug}.jpg")
        compose(os.path.join(work, f"{slug}-desktop.png"), os.path.join(work, f"{slug}-phone.png"), out)
        with open(out, "rb") as handle:
            data = handle.read()
    request = urllib.request.Request(
        f"{SUPABASE}/storage/v1/object/{BUCKET}/{slug}.jpg",
        data=data,
        method="POST",
        headers={
            "apikey": key(),
            "Authorization": f"Bearer {key()}",
            "Content-Type": "image/jpeg",
            "x-upsert": "true",
            "Cache-Control": "max-age=31536000",
        },
    )
    try:
        urllib.request.urlopen(request, timeout=60).read()
    except urllib.error.HTTPError as error:
        sys.exit(f"storing the picture of {slug}: {error.code} {error.read().decode()[:300]}")
    # The version keeps a re-taken picture from being served out of a mail
    # client's cache under the old one.
    url = f"{SUPABASE}/storage/v1/object/public/{BUCKET}/{slug}.jpg?v={int(time.time())}"
    rest("PATCH", f"preview_sites?slug=eq.{slug}", {"shot_url": url}, prefer="return=minimal", repeatable=True)
    print(f"{slug}: {url} ({len(data) // 1024} KB)")


def send(slug):
    secret = os.environ.get("CRON_SECRET")
    if not secret:
        sys.exit("CRON_SECRET is not set; run under with-credential.py")
    # A preview filed to go by text says so, so the endpoint sends it down the
    # text line without asking the mailbox.
    filed = rest("GET", f"preview_sites?slug=eq.{slug}&select=channel")
    body = {"slug": slug}
    if filed and filed[0].get("channel") == "text":
        body["channel"] = "text"
    request = urllib.request.Request(
        SEND,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            answer = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        sys.exit(f"send {slug}: {error.code} {error.read().decode()[:400]}")
    print(json.dumps(answer))
    if answer.get("error") or not answer.get("changed"):
        sys.exit(1)


def instant(value):
    """A timestamp the database wrote, as an aware datetime, or None."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def catch_up(settings, now=None):
    """The outreach catch-up as the settings hold it: when it opened and
    whether it is open now, or (None, False) when none is set.

    It is the one set in taylorurl-com lib/outreach/sending/catch-up.js, read
    from the same four columns. While it is open the letters it holds - sites
    registered before it opened whose letter had not gone - go from its
    opening rather than from 8:00, and outside the day's cap.
    """
    now = now or datetime.now(timezone.utc)
    since, opened, until = (instant(settings.get(name)) for name in
                            ("catch_up_held_since", "catch_up_from", "catch_up_until"))
    if not (since and opened and until) or since >= opened:
        return None, False
    return opened, opened <= now < until


def day_start():
    """When Houston's day began, as Houston's local time and as the UTC
    instant PostgREST is asked about."""
    from zoneinfo import ZoneInfo

    local = datetime.now(ZoneInfo("America/Chicago"))
    start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return local, start.isoformat().replace("+00:00", "Z")


def sent_today_count():
    """Preview letters that went today, less the ones a catch-up held.

    The day is Houston's, so a letter sent at five in the afternoon counts
    toward that day and not toward the next morning's run. A catch-up's held
    letters are left out on the day it opened, so the backlog does not spend
    the cap the day's own letters are paced by. A preview sent by text is not
    a letter and spends none of it.
    """
    local, start = day_start()
    houston = local.tzinfo
    rows = rest("GET", f"preview_sites?select=slug,created_at,sent_at&channel=eq.email&sent_at=gte.{start}") or []
    settings = rest("GET", "outreach_settings?select=catch_up_held_since,catch_up_from,catch_up_until&limit=1")
    opened, _ = catch_up(settings[0] if settings else {})
    if opened and opened.astimezone(houston).date() == local.date():
        rows = [row for row in rows
                if not (instant(row["created_at"]) < opened <= instant(row["sent_at"]))]
    return len(rows)


def sent_today():
    print(sent_today_count())


def backlog():
    """The letters of registered sites waiting to go, the most letters the
    mailbox sent on one Houston day of the last week, and whether the wait is
    long enough that nothing new should be built:
    {"waiting", "best_day", "limit", "full"}."""
    from zoneinfo import ZoneInfo

    houston = ZoneInfo("America/Chicago")
    waiting = len(rest("GET", "preview_sites?select=id&channel=eq.email&sent_at=is.null&prospect_id=not.is.null") or [])
    since = (datetime.now(timezone.utc) - timedelta(days=BACKLOG_LOOKBACK)).isoformat().replace("+00:00", "Z")
    days = {}
    for row in rest("GET", f"preview_sites?select=sent_at&channel=eq.email&sent_at=gte.{since}") or []:
        day = instant(row["sent_at"]).astimezone(houston).date()
        days[day] = days.get(day, 0) + 1
    best = max(days.values(), default=0)
    limit = max(BACKLOG_DAYS * best, BACKLOG_FLOOR)
    return {"waiting": waiting, "best_day": best, "limit": limit, "full": waiting >= limit}


def texts_sent_today():
    """Texts the text line sent today, Houston's day, first texts and
    follow-ups alike: the count the line's own daily cap is held to."""
    _, start = day_start()
    return len(rest("GET", f"outreach_texts?select=id&direction=eq.outbound&sent_at=gte.{start}") or [])


def main(argv):
    if not argv:
        sys.exit(__doc__)
    command, rest_args = argv[0], argv[1:]
    if command == "candidates":
        candidates(int(rest_args[0]) if rest_args else None)
    elif command == "waiting":
        waiting()
    elif command == "skip" and len(rest_args) >= 2:
        skip(rest_args[0], " ".join(rest_args[1:]))
    elif command == "register" and len(rest_args) == 3:
        register(*rest_args)
    elif command == "live" and len(rest_args) == 1:
        live(rest_args[0])
    elif command == "shot" and len(rest_args) == 1:
        shot(rest_args[0])
    elif command == "send" and len(rest_args) == 1:
        send(rest_args[0])
    elif command == "sent-today":
        sent_today()
    elif command == "texts-today":
        print(texts_sent_today())
    elif command == "backlog":
        found = backlog()
        print(json.dumps(found))
        if found["full"]:
            sys.exit(3)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
