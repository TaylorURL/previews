// Set on .taylorurl.com by the studio's console and by opening any preview
// with `?staff`, so the studio's own browsers never count as a prospect.
const STAFF_COOKIE = 'tu_staff';
const BOTS = /bot|crawl|spider|slurp|preview|scan|headless|lighthouse|pagespeed|python|curl|wget|node|axios|go-http|java\//i;
// A visit counts once it has been on screen this long, or as soon as the
// reader scrolls, taps or clicks. Link scanners load a page and leave.
const LOOKED_MS = 4000;

function ours() {
  if (/(?:^|;\s*)tu_staff=1/.test(document.cookie)) return true;
  if (new URLSearchParams(location.search).has('staff')) {
    document.cookie = `${STAFF_COOKIE}=1; domain=.taylorurl.com; path=/; max-age=315360000; samesite=lax; secure`;
    return true;
  }
  return false;
}

function automated() {
  return navigator.webdriver || BOTS.test(navigator.userAgent) || !navigator.languages?.length;
}

// Counted by the studio's API, not the database directly, so it can check the visit's network:
// a mail scanner runs a real browser and waits out timers, and only its network gives it away.
const VIEW_ENDPOINT = 'https://www.taylorurl.com/api/preview-view';

function send(brand) {
  const body = JSON.stringify({ slug: brand.slug, template: brand.template });
  // Sent as text/plain, so the browser never asks first.
  const blob = new Blob([body], { type: 'text/plain' });
  if (!(navigator.sendBeacon && navigator.sendBeacon(VIEW_ENDPOINT, blob))) {
    fetch(VIEW_ENDPOINT, { method: 'POST', body, keepalive: true, mode: 'no-cors' }).catch(() => {});
  }
}

/** Whether this visit is a prospect's: a preview, not the studio's own browser, not automated.
 * The view count and the tracker both ask this, so they agree. */
export function counts(brand) {
  return Boolean(brand?.preview) && !ours() && !automated();
}

/** Calls `then` once the page is really looked at: on screen a few seconds, or scrolled,
 * tapped or clicked. A page loaded and left never reaches it. */
export function whenLooked(then) {
  let done = false;
  let timer = null;
  const events = ['scroll', 'pointerdown', 'keydown', 'touchstart'];
  const count = () => {
    if (done) return;
    done = true;
    clearTimeout(timer);
    events.forEach((name) => removeEventListener(name, count));
    document.removeEventListener('visibilitychange', watch);
    then();
  };
  const watch = () => {
    clearTimeout(timer);
    if (document.visibilityState === 'visible') timer = setTimeout(count, LOOKED_MS);
  };
  events.forEach((name) => addEventListener(name, count, { once: true, passive: true }));
  document.addEventListener('visibilitychange', watch);
  watch();
}

/** Counts a prospect viewing their preview, once per visit, after the page is really looked at. */
const watching = new Set();

export function recordView(brand) {
  if (watching.has(brand.slug) || !counts(brand)) return;
  watching.add(brand.slug);
  const key = `viewed:${brand.slug}`;
  try {
    if (sessionStorage.getItem(key)) return;
  } catch {
    // Storage refused; count the visit anyway.
  }
  whenLooked(() => {
    try {
      sessionStorage.setItem(key, '1');
    } catch {
      // Nothing to remember it in.
    }
    send(brand);
  });
}
