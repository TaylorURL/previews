/**
 * The src and srcset for an image. A path under /brands/ has -800 and -1600
 * webp files beside it; an Unsplash URL is resized on request.
 */
export function pic(src) {
  if (!src) return {};
  if (src.startsWith('https://images.unsplash.com/')) {
    const at = (w) => `${src}?auto=format&fit=crop&q=65&w=${w}`;
    return { src: at(1400), srcSet: [640, 1000, 1400, 2000].map((w) => `${at(w)} ${w}w`).join(', ') };
  }
  if (/\.(webp|png|jpe?g|svg)$/.test(src)) return { src };
  return { src: `${src}-1600.webp`, srcSet: `${src}-800.webp 800w, ${src}-1600.webp 1600w` };
}

export function telHref(phone = '') {
  return `tel:+1${phone.replace(/\D/g, '').replace(/^1/, '')}`;
}

export function mapsHref(b) {
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`${b.name} ${b.address} ${b.town} ${b.state}`)}`;
}

export function ratingLine(b) {
  if (!b.rating || !b.reviewCount) return null;
  return `${Number(b.rating).toFixed(1)} from ${b.reviewCount.toLocaleString()} Google reviews`;
}

/**
 * The weights display type is set in: a serif face at its regular weight, a
 * sans one bold, so a heading never reads thin at sixty pixels.
 */
export function displayVars(brand) {
  const stack = String(brand?.heading || '');
  const serif = /serif/.test(stack.replace(/sans-serif/g, ''));
  return serif
    ? { '--display-weight': 400, '--display-weight-2': 400, '--display-tracking': '-0.005em' }
    : { '--display-weight': 700, '--display-weight-2': 600, '--display-tracking': '-0.022em' };
}

/** The brand's colors and fonts as custom properties on the template root. */
export function brandVars(brand) {
  const vars = {};
  for (const [key, value] of Object.entries(brand)) {
    if (typeof value === 'string' && !['fonts', 'logo'].includes(key)) vars[`--${key}`] = value;
  }
  return vars;
}
