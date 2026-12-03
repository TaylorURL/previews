/** The relative luminance of a #rrggbb color, 0 for black to 1 for white. */
export function luminance(hex = '#ffffff') {
  const c = hex.replace('#', '');
  const full = c.length === 3 ? c.replace(/./g, (x) => x + x) : c;
  const [r, g, b] = [0, 2, 4].map((i) => {
    const v = parseInt(full.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** `value` when it is a #rrggbb color, `fallback` when it is not. */
export function hexOr(value, fallback) {
  return /^#[0-9a-f]{6}$/i.test(String(value || '').trim()) ? String(value).trim() : fallback;
}

/** `hex` moved toward `target` by `share` (0 to 1), as CSS color-mix would draw it. */
export function mixHex(hex, target, share) {
  const parse = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const a = parse(hexOr(hex, '#ffffff'));
  const t = parse(hexOr(target, '#000000'));
  return `#${a.map((v, i) => Math.round(v + (t[i] - v) * share).toString(16).padStart(2, '0')).join('')}`;
}
