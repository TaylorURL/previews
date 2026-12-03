# Previews

Preview websites in a local business's own brand, one per business at `<slug>.taylorurl.com`, linked from the
letter or text TaylorURL sends them. Each page carries a bar saying it is a preview and is kept out of search.

Read `Pipeline.md` before working on `scripts/` (how brand files are built, checked and sent).

## Brand files

- One business is one file: `src/brands/<slug>.json` (details, colors, fonts, logo, copy).
- Photos go in `public/brands/<slug>/` as webp at 800 and 1600 wide (`<name>-800.webp`, `<name>-1600.webp`).
- Every fact comes from the business's own website or its Google listing. Borrow nothing from another business;
  leave out anything unknown rather than guess.
- A file with `"draft": true` is a rough draft built on request, not an outreach preview; its bar says so.

## How a request picks its business and page

- `vercel.json` rewrites `<slug>.taylorurl.com` to `/b/<slug>` and `<slug>.taylorurl.com/<path>` to
  `/b/<slug>/<path>`, and sends `X-Robots-Tag: noindex, nofollow` on every path.
- A template name as the subdomain (`plumbing`, `salon`) serves that template's sample brand, `sample-<key>`.
- Off the real subdomains (localhost, a Vercel preview URL), `?b=<slug>` picks the business and `?p=<path>` the page.
- Each brand file is its own chunk, so a page loads one business.

## Templates

- A template is `src/views/templates/<key>/<Name>View.jsx`; `<key>` is the `template` value brand files use
  (`hvac`, `realestate`). The template table keys each view by its folder name.
- Pieces only one template uses sit in its `parts/` folder; its pure helpers in `src/utils/templates/`.
- The comment block at the top of each view lists every brand field it reads. Keep it true when a field changes:
  the builder and its agents fill brand files from it.
- A view may export `pages(b)`, the paths beyond the home page it draws for that business.

## Build and run

```bash
npm install
npm run dev          # then open http://localhost:5173/?b=<slug>
npm run build
```

`npm run build` runs the client build, the server build of `src/EntryServer.jsx` and
`scripts/services/pages/PagePrerenderService.js`, which writes every page of every business to `dist/b/<slug>.html`
and `dist/b/<slug>/<path>.html`, and moves the shell to `dist/b/shell.html`.

## Release

- A merge to `main` deploys the site on Vercel.
- A Raspberry Pi also builds from `origin/main` at :10 and :40 every hour and sends real letters. A broken import
  or a moved path on `main` stops letters at the next run.
