# Pipeline: building, checking and sending previews

The builder lives in `scripts/` (Python package `scripts.*` plus node helpers). Run every command from the repo
top. It needs Python with `numpy` and `Pillow`, and calls the `claude` command on the subscription, never an API key.

## What the Pi runs (do not rename alone)

- `python3 -m scripts.autobuild.pipeline` (`--catch-up`, `--send`): the scripted run, every :10 and :40.
- `python3 -m scripts.autobuild.parked`: the weekday-morning run that finishes parked businesses.
- `python3 -m scripts.services.letters.LetterCountService`: the Monday letter count.
- `git clean -fdq src/brands public/brands .autobuild` before each build, and `git show origin/main:src/brands/<slug>.json`.

These names live in scripts in `bradley-t-t/intelligence` (installed on the Pi's `~/bin`). Change them only in
the same window as those scripts, or the next Pi run fails and no letters go.

## How a brand file is built

`scripts/services/brands/BrandBuildService.py` reads the business's home page and the pages it links to, then
fills the brand file in three model calls:

1. The fact sheet (`scripts/services/facts/FactService.py`): what their pages and listing say, each item with
   the words on the page that state it. Items whose words are not really on that page are dropped.
2. The copy (`scripts/services/copy/CopyService.py`, in the voice `scripts/constants/prompts/CopyVoice.md`
   gives each trade): every sentence cites the facts it rests on.
3. The proof: a sentence is kept only when every number, name, town, licence, price and claim word in it is in
   the fact sheet or listing, and a second call finds every claim supported. A failing sentence is rewritten
   once, then dropped.

- Reviews are quoted word for word only: Google reviews (Places API) when `PLACES_API_KEY` is set and the row has
  a `place_id`, else the testimonials on their own site.
- Photos come from their own pages; `scripts/services/websites/WebsitePhotoService.mjs` opens the pages in a
  headless browser when the source gives too few. Every photo passes the quality and vision checks.
- A business with no usable logo is never parked for it; its name is set in type.
- The outdoor and industrial templates read the hvac brand shape, and health the professional one, so one
  builder fills them all; the template comes from the prospect's `industry`.
- What a build read and wrote is kept in `.autobuild/facts/<slug>.json`.

## The gates a preview passes before its letter

- `scripts/services/brands/BrandCheckService.py` proves every written sentence, review, phone line, language,
  credential and name against the fact sheet, the Places answer or their pages.
- The review (`scripts/services/previews/PreviewReviewService.py`) looks at every page and sends fixes.
- The comparison (`scripts/services/previews/PreviewVersusService.py`) sets the preview beside their own site.
  Only a preview scoring at least `PREVIEW_VERSUS_FLOOR` (6) and leading by `PREVIEW_VERSUS_MARGIN` (1.75) gets
  its letter; the rest are parked with why.

## A hand-built brand file

```bash
npm run build
python3 -m scripts.services.previews.PreviewGateService check <slug>
python3 -m scripts.services.previews.PreviewGateService logo <url-or-file> <slug>
python3 -m scripts.services.previews.PreviewGateService photo [--slot hero|card] <url-or-file>...
python3 -m scripts.services.previews.PreviewGateService facts <slug> <site.json>
python3 -m scripts.services.previews.PreviewVersusService <slug> <their-website> [trade]
```

`check` exits 1 on any problem. `logo` cuts the background away and writes `logo.webp` and a one-color
`logo-mono.webp`, or refuses a logo that cannot sit cleanly; copy the fields it prints. `photo` says whether a
photo can be used and in which slot. `facts` lists what their site tells a customer that the brand file does not.

## Tests

The review runs two tests as a gate before any builder fix lands (`SELFTESTS` in
`PreviewReviewService.py`):

```bash
python3 -m scripts.services.facts.__tests__.test_FactService
python3 -m scripts.services.websites.__tests__.test_WebsiteService
```

Run the landing test by hand after changing `land()`, `merge()` or `gh()` in `scripts/autobuild/pipeline.py`:
`python3 -m scripts.autobuild.__tests__.test_pipeline`.

## Parked businesses and the backlog

- A parked business keeps what the script made so far as a draft outside the checkout
  (`scripts/services/drafts/DraftService.py`). The morning run restores each draft and gives one Claude turn per
  business to fix the reason it was parked, using `scripts/constants/prompts/ParkedBrief.md` and `ParkedFix.md`.
- Neither run builds a site while enough letters already wait for the mailbox
  (`scripts/services/letters/LetterService.py backlog`).
