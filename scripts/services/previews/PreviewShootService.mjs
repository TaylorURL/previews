// Shoots every page of each built site (npm run build first) at desktop and phone size, for the
// review. node scripts/services/previews/PreviewShootService.mjs <dir> <slug>...

import { createServer } from 'node:http';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize, relative } from 'node:path';
import { chromium } from 'playwright-core';
import { browserPath } from '../../constants/browsers/ChromiumConfig.mjs';

const [dir, ...slugs] = process.argv.slice(2);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.json': 'application/json', '.woff2': 'font/woff2' };

const server = createServer((req, res) => {
  const path = normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^(\.\.[/\\])+/, '');
  const file = join('dist', path);
  if (!existsSync(file) || path.endsWith('/')) return res.writeHead(404).end();
  res.writeHead(200, { 'Content-Type': TYPES[extname(file)] || 'application/octet-stream' }).end(readFileSync(file));
}).listen(0);
const port = server.address().port;

/** The site's pages: its home page, then every page under its own folder. */
function pagesOf(slug) {
  const pages = [['home', `/b/${slug}.html`]];
  const walk = (folder) => {
    if (!existsSync(folder)) return;
    for (const name of readdirSync(folder).sort()) {
      const path = join(folder, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (name.endsWith('.html')) {
        const rel = relative(join('dist', 'b', slug), path).replace(/\.html$/, '');
        pages.push([rel.replace(/[\\/]/g, '-'), `/b/${slug}/${rel}.html`]);
      }
    }
  };
  walk(join('dist', 'b', slug));
  return pages;
}

const browser = await chromium.launch({ executablePath: browserPath() });
const out = {};
try {
  for (const slug of slugs) {
    const folder = join(dir, slug);
    mkdirSync(folder, { recursive: true });
    const site = {};
    const errors = [];
    for (const [name, viewport, mobile] of [['desktop', { width: 1440, height: 900 }, false], ['phone', { width: 390, height: 844 }, true]]) {
      const context = await browser.newContext({ viewport, isMobile: mobile, hasTouch: mobile, deviceScaleFactor: 1 });
      const page = await context.newPage();
      for (const [key, path] of pagesOf(slug)) {
        try {
          await page.goto(`http://127.0.0.1:${port}${path}?staff`, { waitUntil: 'networkidle', timeout: 45000 });
          await page.evaluate(() => document.fonts.ready);
          // Scrolls every lazy picture into view and waits for all of them, so a picture low on the
          // page is drawn before the shot is taken.
          await page.evaluate(async () => {
            for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 50)); }
            window.scrollTo(0, 0);
          });
          await page.evaluate(async () => {
            const waits = [...document.images].map((img) =>
              img.complete && img.naturalWidth
                ? Promise.resolve()
                : img.decode().catch(() => {}));
            await Promise.race([Promise.all(waits), new Promise((r) => setTimeout(r, 15000))]);
          });
          await page.waitForTimeout(500);
          const file = join(folder, `${key}-${name}.png`);
          await page.screenshot({ path: file, fullPage: true });
          site[key] = { ...(site[key] || { path }), [name]: file };
        } catch (error) {
          errors.push(`${path} at ${name} size: ${String(error.message).slice(0, 160)}`);
        }
      }
      await context.close();
    }
    out[slug] = { ...site, ...(errors.length ? { errors } : {}) };
  }
} finally {
  await browser.close();
  server.close();
}
console.log(JSON.stringify(out));
