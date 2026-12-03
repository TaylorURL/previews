"""The review every preview gets before its letter can go, and the fixes it sends for.

    python3 -m scripts.services.previews.PreviewReviewService [--no-fix] [--site <their-website>] <slug>...

Run from the previews repository after `npm run build`. Exits 1 when any site
still has a fault once the fixes are in, or is not clearly better than the
business's own website. Each business's website is looked up by its slug or
name when SUPABASE_SERVICE_ROLE_KEY is set; --site gives it for a single slug.

Every page of each site is photographed whole at desktop and phone size
(PreviewShootService.mjs) and shown to a model that sees, which names what the studio would
not send: a logo boxed or fading into its ground, a photo blurred, stretched or
badly cropped, words that cannot be read, anything overlapping, cut off, broken
or empty.

What it finds is sorted by where it comes from. A fault in how a template
draws a page shows for every business on that template, so it is fixed there,
once: an agent is given every finding for that template, with the pictures,
and changes the template, the shared components or the builder so the fault
cannot come back for anyone. Never the one site alone, and never by adding
another check on top. A fault in one business's own material (its photo, its
words) is fixed in the rule that let it through where there is one, and in
that business's brand file where there is not. One agent works one template at
a time, so no two edit the same files, and each is shown the fixes the review
has already landed, so a fault that comes back is traced to why its fix did
not hold rather than patched a second time.

After the fixes the site is built again and every business on a changed
template is drawn again; an agent's change that breaks any of them is taken
back whole. The batch is then photographed and looked at once more, and that
is the last look: a site that passes is stamped (.autobuild/<slug>.review.json,
against its brand file as it stands), and `LetterService.py register` refuses a site
without a stamp that matches, so no letter can point at a preview the review
has not passed. A site still failing is reported with what is wrong, and waits.

A site with nothing wrong is then set beside the business's own website
(PreviewVersusService.py): one model sees both home pages, the tops the letter shows and the
whole desktop page, without being told which is the preview, and scores each.
Only a preview clearly better than what they have now is stamped; one that is
not is reported with why ("not clearly better than their current site: ..."),
so the run parks it with that reason and the morning session sees it. The
scores go in the stamp, in .autobuild/<slug>.versus.json and in what run()
returns, for the run's report.

The look, the fixes and the comparison run through the `claude` command, as
the vision check does. Without it nothing is stamped, so nothing is sent
unreviewed.
"""

import os

os.environ.setdefault("no_proxy", "*")

import glob
import hashlib
import json
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from PIL import Image

from . import PreviewVersusService as versus, PreviewVisualService as visual
from ..images import ImageVisionService as vision
from ..brands.BrandBatchService import ROOT, render

SHOTS = os.path.join(ROOT, ".autobuild", "review")
FIX_MODEL = os.environ.get("PREVIEW_FIX_MODEL") or "claude-opus-5-5"
FIX_MINUTES = int(os.environ.get("PREVIEW_FIX_MINUTES") or 20)
# Pages looked at besides the home page, and sites looked at side by side.
OTHER_PAGES = 6
AT_ONCE = 3

# What the model is told the pictures are; filled per site.
REVIEW_PROMPT = (
    "These are screenshots of a website the studio built for a small local business, to send to its owner as a "
    "preview. They are listed below with what each shows. Review them as the studio's art director would before "
    "the owner sees them, and name every fault. A fault is any of these: the logo sits in a visible box or patch "
    "of another color, shows a halo or rough edge, fades into the color behind it, is squashed, cropped, blurry or "
    "pixelated, or has the business's name set beside a logo that already spells it; a photo is blurry, pixelated, "
    "stretched, badly cropped (heads or the subject cut off), is a logo, graphic, flyer or screenshot standing in "
    "for a photo, carries a watermark, or is the same picture twice on one page; words cannot be read (over a "
    "photo, or too faint against their ground), run out of their box, are cut off, overlap something, or are "
    "placeholder, broken or nonsense text; a heading or list item is plainly not what the section says it is "
    "(a sentence or a menu link listed as a service); anything overlaps, is cut off at the side, is misaligned "
    "against its row, leaves a blank that reads as something missing (half a section or a hero standing empty, an "
    "empty box or band), or looks broken or empty; a button or icon is missing its label or its picture. Columns "
    "side by side that end at different heights, and cards in a row drawn to one height with their links along "
    "the bottom, are how the pages are laid out and are not faults. Ignore the dark strip at the very top that says the page is a preview, the call and booking bar "
    "fixed to the bottom of a phone screen, and anything cut by a screenshot's own edge. Matters of taste are not "
    "faults. For each fault give: picture, the file name it shows in; where, the page and part of the page; what, "
    "one plain sentence; and source: 'template' when it comes from the design or code that draws the page and "
    "would show for any business on this design (spacing, overlap, a part that breaks at phone size, the "
    "design's own colors), or 'business' when it comes from this business's own material (its logo file, its "
    "photos, its words, its colors). An empty list when there is nothing wrong."
)

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "problems": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "picture": {"type": "string"},
                    "where": {"type": "string"},
                    "what": {"type": "string"},
                    "source": {"type": "string", "enum": ["template", "business"]},
                },
                "required": ["picture", "where", "what", "source"],
            },
        }
    },
    "required": ["problems"],
}

FIX_PROMPT = """You are fixing faults the studio's review found on preview websites built with the `{template}` \
template of this repository (a Vite and React site; each business is a brand file in src/brands/<slug>.json drawn \
by src/views/templates/; the builder that writes brand files from a business's own website is scripts/services/).

The faults, each with the screenshot it was seen in (open them with Read):

{findings}

Fix each where it comes from, so it cannot come back for any business:
- A fault from the design or code (source "template") is fixed in the template, its parts under \
src/views/templates/, the shared components (src/components/, src/services/, src/utils/) or the build's rules \
(scripts/services/brands/BrandComposeService.py, BrandBuildService.py, ImageService.py, LogoService.py). Fix the cause for every business on the \
template, not the one site.
- A fault in one business's own material (source "business") is fixed in the builder rule that let it \
through where there is one, so the next business is spared it too, and in that business's brand file, \
src/brands/<slug>.json, where there is not. Never edit another business's brand file, and never edit a picture.
- Do not add a check, a gate, a test or a vision prompt, and do not loosen one: the point is that the fault \
is gone, not that it is caught. Do not touch scripts/services/letters/LetterService.py, scripts/autobuild/pipeline.py, \
scripts/services/previews/PreviewReviewService.py or scripts/utils/letters/LetterUtility.py.
- Match the surrounding code: its naming, its comments, its Tailwind idiom. Change as little as the fix needs.

Fixes the review has made before:
{history}
A fault that matches one of these means that fix did not hold: find why, and fix that, rather than adding a \
second fix on top of the first.

Prove each fix: run `npm run build`, then `node scripts/services/previews/PreviewShootService.mjs .autobuild/review/check <slug>` for \
the sites named above and Read the new screenshots. `node scripts/services/previews/PreviewLayoutService.mjs - <slug>` measures what the \
gate measures (a photo drawn past its pixels or cropped to a sliver, a section left empty, a page wider than the \
screen); a change that adds anything to it is taken back. A change to the builder in scripts/services/ is proved \
by `python3 -m scripts.services.facts.__tests__.test_FactService` and `python3 -m scripts.services.websites.__tests__.test_WebsiteService`, which must \
still pass; the run that called you runs them again and takes back a builder change they fail. Run every command \
here exactly as written and on its own, from where you start: no `cd` before it and no pipe, redirect or `&&` after \
it, or it is refused. Use no git command but `git diff` and `git status`; the run \
that called you lands the work. Answer with what you fixed (one plain sentence each, in the project's own terms, \
naming the files) and what you left and why."""

FIX_SCHEMA = {
    "type": "object",
    "properties": {
        "fixed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"what": {"type": "string"}, "files": {"type": "array", "items": {"type": "string"}}},
                "required": ["what", "files"],
            },
        },
        "left": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"what": {"type": "string"}, "why": {"type": "string"}},
                "required": ["what", "why"],
            },
        },
    },
    "required": ["fixed", "left"],
}

# Paths an agent's change is read from; the build output and the run's own
# pictures are not changes.
WATCHED = ("src", "scripts", "public", "tailwind.config.js", "index.html")
TEXT = (".json", ".js", ".jsx", ".mjs", ".py", ".css", ".html", ".md")


def log(*parts):
    print(datetime.now().strftime("%H:%M:%S"), "review:", *parts, flush=True)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def template_of(slug):
    with open(os.path.join(ROOT, "src", "brands", f"{slug}.json")) as handle:
        return json.load(handle).get("template")


def shoot(slugs, folder=SHOTS):
    """Every page of each site, photographed: {slug: {page: {"path", "desktop", "phone"}}}."""
    os.makedirs(folder, exist_ok=True)
    done = subprocess.run(["node", "scripts/services/previews/PreviewShootService.mjs", folder, *slugs], cwd=ROOT, capture_output=True,
                          text=True, stdin=subprocess.DEVNULL)
    try:
        return json.loads(done.stdout or "{}")
    except ValueError:
        log("the pages could not be photographed:", done.stderr.strip()[-300:])
        return {}


def _strips(path, height, most):
    with Image.open(path) as image:
        image = image.convert("RGB")
        return [image.crop((0, top, image.width, min(image.height, top + height)))
                for top in range(0, min(image.height, height * most), height)]


def _side_by_side(parts, gap=24):
    width = sum(p.width for p in parts) + gap * (len(parts) - 1)
    out = Image.new("RGB", (width, max(p.height for p in parts)), (128, 128, 128))
    x = 0
    for part in parts:
        out.paste(part, (x, 0))
        x += part.width + gap
    return out


def pictures(slug, site, folder):
    """The site's pages cut into the pictures the model is shown, with what
    each shows: the whole home page at both sizes, and the top of each other
    page at both sizes side by side."""
    out = []
    home = site.get("home") or {}
    if home.get("desktop"):
        strips = _strips(home["desktop"], 1500, 4)
        for i, strip in enumerate(strips, 1):
            path = os.path.join(folder, f"{slug}-home-desktop-{i}.png")
            strip.save(path)
            out.append((path, f"the home page on a desktop screen, part {i} of {len(strips)}, top to bottom"))
    if home.get("phone"):
        path = os.path.join(folder, f"{slug}-home-phone.png")
        _side_by_side(_strips(home["phone"], 1600, 4)).save(path)
        out.append((path, "the home page on a phone, cut into strips set side by side, read left to right"))
    others = [k for k in site if k not in ("home", "errors") and isinstance(site[k], dict)]
    # The section pages first, then the detail pages under them.
    others.sort(key=lambda k: (k.count("-"), k))
    for key in others[:OTHER_PAGES]:
        page = site[key]
        parts = []
        if page.get("desktop"):
            parts.append(_strips(page["desktop"], 1800, 1)[0])
        if page.get("phone"):
            parts.append(_strips(page["phone"], 1800, 1)[0])
        if not parts:
            continue
        path = os.path.join(folder, f"{slug}-{key}.png")
        _side_by_side(parts).save(path)
        out.append((path, f"the {page['path'].rsplit('/', 1)[-1][:-5]} page ({page['path']}): its top on a desktop "
                          "screen, and beside it its top on a phone"))
    return out


def look(slug, site):
    """What the model finds wrong with one site: a list of findings, or None
    when it could not look."""
    folder = os.path.join(SHOTS, slug)
    os.makedirs(folder, exist_ok=True)
    shown = pictures(slug, site, folder)
    if not shown:
        log(slug, "no page of it could be photographed:", "; ".join(site.get("errors") or [])[:300])
        return None
    listed = "\n".join(f"{i:02d}.jpg: {what}" for i, (_, what) in enumerate(shown, 1))
    got = vision.ask(f"{REVIEW_PROMPT}\n\nThe pictures:\n{listed}", [p for p, _ in shown], REVIEW_SCHEMA, longest=1600)
    if not got:
        return None
    by_name = {f"{i:02d}.jpg": path for i, (path, _) in enumerate(shown, 1)}
    found = []
    for item in got["answer"].get("problems", []):
        name = os.path.basename(str(item.get("picture", "")))
        found.append({
            "slug": slug,
            "picture": by_name.get(name, ""),
            "where": str(item.get("where", ""))[:160],
            "what": str(item.get("what", ""))[:300],
            "source": item.get("source") if item.get("source") in ("template", "business") else "template",
        })
    return found


def look_all(slugs):
    """{slug: findings or None} for every site, a few looked at side by side."""
    shots = shoot(slugs)
    found = {}
    with ThreadPoolExecutor(AT_ONCE) as pool:
        futures = {slug: pool.submit(look, slug, shots.get(slug) or {}) for slug in slugs}
        for slug, future in futures.items():
            try:
                found[slug] = future.result()
            except Exception as error:
                log(slug, "could not be looked at:", type(error).__name__, str(error)[:200])
                found[slug] = None
    return found


def history():
    """The fixes the review has landed before, newest first."""
    done = git("log", "origin/main", "-n", "60", "--format=%b")
    lines = [line[len("Review fix: "):] for line in done.stdout.splitlines() if line.startswith("Review fix: ")]
    return lines[:30]


def _status():
    """{path: what git says of it} for the paths an agent may change."""
    done = git("status", "--porcelain", "--untracked-files=all", "--", *WATCHED)
    out = {}
    for line in done.stdout.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        out[path] = line[:2]
    return out


def _snapshot(paths):
    """The text of each changed text file as it stands, to put back if need be."""
    kept = {}
    for path in paths:
        full = os.path.join(ROOT, path)
        if path.endswith(TEXT) and os.path.isfile(full):
            with open(full, "rb") as handle:
                kept[path] = handle.read()
    return kept


def _changed_by(before_status, before_text):
    """The paths the agent changed: new to git's list, or changed in text since."""
    after = _status()
    changed = [p for p in after if p not in before_status]
    for path in before_status:
        full = os.path.join(ROOT, path)
        if path in before_text:
            now = open(full, "rb").read() if os.path.isfile(full) else None
            if now != before_text[path]:
                changed.append(path)
    return sorted(set(changed))


def _take_back(changed, before_status, before_text):
    for path in changed:
        full = os.path.join(ROOT, path)
        if path in before_text:
            with open(full, "wb") as handle:
                handle.write(before_text[path])
        elif path in before_status:
            continue
        elif git("ls-files", "--error-unmatch", path).returncode == 0:
            git("checkout", "HEAD", "--", path)
        elif os.path.exists(full):
            os.remove(full)


def _env():
    return vision._env()


def dispatch(template, findings, budget):
    """One agent on one template's findings. Returns its answer and the paths
    it changed, or (None, []) when it could not run."""
    listed = "\n".join(
        f"{i}. {f['slug']} ({'its own material' if f['source'] == 'business' else 'the template'}), "
        f"{f['where']}: {f['what']}" + (f" [screenshot: {f['picture']}]" if f["picture"] else "")
        for i, f in enumerate(findings, 1))
    past = "\n".join(f"- {line}" for line in history()) or "- none yet"
    prompt = FIX_PROMPT.format(template=template, findings=listed, history=past)
    before_status = _status()
    before_text = _snapshot(before_status)
    command = [
        vision.claude_bin(), "-p", "--model", FIX_MODEL, "--permission-mode", "acceptEdits",
        "--tools", "Read,Edit,Write,Glob,Grep,Bash",
        "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep", "Bash(npm run build)",
        "Bash(node scripts/services/previews/PreviewShootService.mjs:*)", "Bash(node scripts/services/previews/PreviewLayoutService.mjs:*)", "Bash(git diff:*)",
        "Bash(git status:*)", "Bash(python3 -m scripts.services.facts.__tests__.test_FactService:*)",
        "Bash(python3 -m scripts.services.websites.__tests__.test_WebsiteService:*)",
        "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--output-format", "json",
        "--json-schema", json.dumps(FIX_SCHEMA), prompt,
    ]
    try:
        # In a session of its own, so a timeout ends the build or browser the
        # agent started too: one left running goes on writing dist/ while the
        # comparison photographs it, and the preview answers 404.
        agent = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 stdin=subprocess.DEVNULL, env=_env(), start_new_session=True)
        try:
            stdout, _ = agent.communicate(timeout=max(60, budget))
        except subprocess.TimeoutExpired:
            os.killpg(agent.pid, signal.SIGKILL)
            agent.communicate()
            raise
        out = json.loads(stdout or "{}")
        answer = out.get("structured_output") if not out.get("is_error") else None
    except subprocess.TimeoutExpired:
        log(template, "the fixing agent ran out of time")
        answer = None
    except (OSError, ValueError) as error:
        log(template, "the fixing agent could not run:", str(error)[:200])
        answer = None
    changed = _changed_by(before_status, before_text)
    if answer is None:
        _take_back(changed, before_status, before_text)
        return None, []
    return answer, (changed, before_status, before_text)


SELFTESTS = ("scripts.services.facts.__tests__.test_FactService", "scripts.services.websites.__tests__.test_WebsiteService")


def _build(changed=()):
    """Whether the site still builds and the builder still loads: a fix in
    BrandComposeService.py or BrandBuildService.py that no longer imports would stop the next run. A
    fix that changed the builder must also pass its self-tests, which hold
    what every business's build depends on."""
    done = subprocess.run([sys.executable, "-c", "import scripts.autobuild.pipeline, scripts.services.previews.PreviewGateService, scripts.services.letters.LetterService"],
                          cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        return False, done.stderr[-400:]
    if any(path.startswith("scripts/") and path.endswith(".py") for path in changed):
        for test in SELFTESTS:
            done = subprocess.run([sys.executable, "-m", test], cwd=ROOT, capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL)
            if done.returncode != 0:
                return False, f"{test} failed: {(done.stderr or done.stdout)[-400:]}"
    done = subprocess.run(["npm", "run", "build"], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return done.returncode == 0, done.stderr[-400:]


def _drawn(template):
    """Every business on a template, drawn by the server build: {slug: problems}."""
    slugs = []
    for path in glob.glob(os.path.join(ROOT, "src", "brands", "*.json")):
        try:
            with open(path) as handle:
                if json.load(handle).get("template") == template:
                    slugs.append(os.path.basename(path)[:-5])
        except ValueError:
            continue
    return {slug: problems for slug, problems in render(sorted(slugs)).items() if problems}


def _measured(slugs):
    """What the layout check measures wrong on each site's home page, the gate's
    own measure without its look: {slug: [problems]}."""
    if not slugs:
        return {}
    out = subprocess.run(["node", "scripts/services/previews/PreviewLayoutService.mjs", "-", *slugs], cwd=ROOT, capture_output=True, text=True,
                         stdin=subprocess.DEVNULL)
    try:
        seen = json.loads(out.stdout or "{}")
    except ValueError:
        seen = {}
    return {slug: sorted(seen[slug]["problems"] + visual.look(seen[slug], ask_vision=False)) for slug in slugs if slug in seen}


def fix(findings, deadline):
    """Sends an agent for each template's findings, one after another, keeping
    a change only when the site still builds, every business on that template
    still draws, and the layout check measures nothing new on the sites it was
    fixing. Returns the fixes kept and the paths they changed."""
    by_template = {}
    for f in findings:
        by_template.setdefault(template_of(f["slug"]), []).append(f)
    kept, paths = [], []
    for template, items in by_template.items():
        budget = min(FIX_MINUTES * 60, deadline - time.time())
        if budget < 5 * 60:
            log("no time left to fix", template)
            break
        before = _drawn(template)
        sites = sorted({f["slug"] for f in items})
        measured = _measured(sites)
        log(f"sending an agent for {len(items)} finding(s) on {template}")
        answer, change = dispatch(template, items, budget)
        if answer is None:
            # Its changes were taken back, but a build it ran may have left
            # dist/ drawn from them, or half drawn: dist/ is built again from
            # the tree as it stands before anything is photographed from it.
            _build()
            continue
        if not change or not change[0]:
            continue
        changed, before_status, before_text = change
        built, why = _build(changed)
        after = _drawn(template) if built else {}
        broke = {s: p for s, p in after.items() if p != before.get(s)}
        if built and not broke:
            # A fix that trades one fault for another is no fix: a photo drawn
            # past its pixels to close a gap is taken back like a broken build.
            now = _measured(sites)
            broke = {s: new for s in sites if (new := [p for p in now.get(s, []) if p not in measured.get(s, [])])}
        if not built or broke:
            log(template, "the fix was taken back:", why if not built else json.dumps(broke)[:300])
            _take_back(changed, before_status, before_text)
            _build()
            continue
        for item in answer.get("fixed", []):
            kept.append(f"{template}: {item['what']}")
        for item in answer.get("left", []):
            log(template, "left:", item["what"], "-", item["why"])
        paths += changed
    return kept, sorted(set(paths))


def brand_hash(slug):
    with open(os.path.join(ROOT, "src", "brands", f"{slug}.json"), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def stamp_path(slug):
    return os.path.join(ROOT, ".autobuild", f"{slug}.review.json")


def stamp(slug, compared):
    """Stamps a site the review passed and the comparison found clearly better
    than the business's own; the comparison's scores go with it."""
    os.makedirs(os.path.dirname(stamp_path(slug)), exist_ok=True)
    with open(stamp_path(slug), "w") as handle:
        json.dump({"ok": True, "brand": brand_hash(slug), "at": datetime.now(timezone.utc).isoformat(),
                   "versus": {k: compared[k] for k in ("verdict", "gap", "floor", "margin", "model")}
                   | {"ours": compared["ours"]["overall"], "theirs": compared["theirs"]["overall"]}}, handle)


def passed(slug):
    """Whether the review passed this site as its brand file now stands. A
    stamp from before the comparison with the business's own site was part of
    the review does not count, so such a site is looked at again."""
    try:
        with open(stamp_path(slug)) as handle:
            mark = json.load(handle)
        return (bool(mark.get("ok")) and mark.get("brand") == brand_hash(slug)
                and (mark.get("versus") or {}).get("verdict") == "pass")
    except (OSError, ValueError):
        return False


def businesses_for(slugs):
    """{slug: {"name", "trade", "town", "website"}} for the sites the database
    knows, by the preview's slug or the business's name; for the review run by
    hand, which is given slugs alone. Empty without the service-role key."""
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        return {}
    base = "https://gujgtjqqurildqurpffh.supabase.co/rest/v1/"

    def get(path):
        request = urllib.request.Request(base + path, headers={"apikey": key, "Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode() or "[]")
        except (OSError, ValueError):
            return []

    out = {}
    for slug in slugs:
        found = get(f"preview_sites?slug=eq.{slug}&select=outreach_prospects(name,trade,town,website)")
        row = (found[0].get("outreach_prospects") if found else None) or None
        if not row:
            try:
                with open(os.path.join(ROOT, "src", "brands", f"{slug}.json")) as handle:
                    name = json.load(handle).get("name") or ""
            except (OSError, ValueError):
                name = ""
            found = get("outreach_prospects?select=name,trade,town,website&limit=1&name=eq."
                        + urllib.parse.quote(name)) if name else []
            row = found[0] if found else None
        if row:
            out[slug] = row
    return out


def run(slugs, fix_faults=True, deadline=None, businesses=None):
    """Looks at every page of each site, fixes what it finds where it comes
    from, and looks once more; then sets each site with nothing wrong beside
    the business's own website, once. businesses is {slug: the prospect's row}
    (its name, trade, town and website), looked up when not given. Returns
    {"problems": {slug: [sentences]}, "fixes": [sentences], "changed": [paths],
    "versus": {slug: its comparison, as the run's report carries it}}; a site
    missing from problems passed and is stamped."""
    deadline = deadline or time.time() + 60 * 60
    for slug in slugs:
        if os.path.exists(stamp_path(slug)):
            os.remove(stamp_path(slug))
    found = look_all(slugs)
    fixes, changed = [], []
    faults = [f for slug in slugs for f in (found.get(slug) or [])]
    if faults and fix_faults and vision.available():
        fixes, changed = fix(faults, deadline)
        if changed:
            built, why = _build()
            if not built:
                return {"problems": {s: [f"the site no longer builds: {why}"] for s in slugs}, "fixes": [], "changed": [],
                        "versus": {}}
            again = [s for s in slugs if found.get(s)]
            found.update(look_all(again))
    problems, clean = {}, []
    for slug in slugs:
        seen = found.get(slug)
        if seen is None:
            problems[slug] = [f"the review could not look at it: {vision.last_error or 'no answer'}"]
        elif seen:
            problems[slug] = [f"the review: {f['where']}: {f['what']}" for f in seen]
        else:
            clean.append(slug)
    # Nothing is broken on these; whether each is worth sending is asked once,
    # beside the site the business has now.
    compared = {}
    if clean:
        known = dict(businesses) if businesses is not None else businesses_for(clean)
        compared = versus.compare(clean, known)
    for slug in clean:
        record = compared[slug]
        if record["verdict"] == "pass":
            stamp(slug, record)
        else:
            problems[slug] = [versus.problem(record)]
    return {"problems": problems, "fixes": fixes, "changed": changed,
            "versus": {slug: versus.brief(record) for slug, record in compared.items()}}


def main(argv):
    fix_faults = "--no-fix" not in argv
    site = None
    if "--site" in argv:
        at = argv.index("--site")
        site = argv[at + 1] if at + 1 < len(argv) else None
        argv = argv[:at] + argv[at + 2:]
    slugs = [a for a in argv if not a.startswith("-")]
    if not slugs or (site and len(slugs) != 1):
        print(__doc__)
        return 2
    if not os.path.isdir(os.path.join(ROOT, "dist", "b")):
        print("dist/ is missing: run npm run build first")
        return 1
    businesses = businesses_for(slugs)
    if site:
        businesses[slugs[0]] = dict(businesses.get(slugs[0]) or {}, website=site)
    result = run(slugs, fix_faults, businesses=businesses)
    for line in result["fixes"]:
        print(f"FIXED {line}")
    for path in result["changed"]:
        print(f"CHANGED {path}")
    for slug in slugs:
        problems = result["problems"].get(slug)
        print(("WAIT " if problems else "PASS ") + slug)
        for p in problems or []:
            print(f"     - {p}")
        if result["versus"].get(slug):
            print(f"     versus: {json.dumps(result['versus'][slug])}")
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
