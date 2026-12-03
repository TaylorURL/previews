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
