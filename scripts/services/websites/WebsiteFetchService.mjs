// One page of a site as a browser draws it, for sites that add their words by script. Exits 1
// if it will not open. Usage: node scripts/services/websites/WebsiteFetchService.mjs <url>

import { chromium } from 'playwright-core';
import { browserPath } from '../../constants/browsers/ChromiumConfig.mjs';

const [url] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: browserPath() });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
  process.stdout.write(await page.content());
} catch (error) {
  console.error(String(error).slice(0, 300));
  process.exitCode = 1;
} finally {
  await browser.close();
}
