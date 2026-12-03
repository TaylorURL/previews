function rgb(hex = '') {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex).trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [n >> 16, (n >> 8) & 255, n & 255];
}

function luminance(c) {
  const [r, g, b] = c.map((v) => {
    const x = v / 255;
    return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Text that reads on a brand color: brand ink on light, white on dark. The switch (about
 * 0.2) sits where ink starts to beat white, so a mid blue such as #6b92d2 takes ink. */
export function onColor(hex = '') {
  const c = rgb(hex);
  if (!c) return '#fff';
  return luminance(c) > 0.2 ? 'var(--ink)' : '#fff';
}

/** A button fill: the color itself under a white label, unless the accent is too light to carry
 * white (khaki, sand, pale sage); then a white button with a label from labelOf. */
export function fillOf(hex = '') {
  return onColor(hex) === '#fff' ? hex : '#ffffff';
}

/** The label for a fillOf button: white on a deep accent; on a white button the brand's own text
 * color (--pt), since a darkened khaki or sand still reads as faint grey-brown. */
export function labelOf(hex = '') {
  return onColor(hex) === '#fff' ? '#fff' : 'var(--pt)';
}
