import { useId } from 'react';

/** A fine repeating pattern, drawn in white at the strength the tone asks for. */
function patternTile(kind) {
  if (kind === 'dots') return { size: 22, body: <circle cx="11" cy="11" r="1.3" fill="#fff" fillOpacity="0.2" /> };
  if (kind === 'diagonal') return { size: 16, body: <path d="M-4 20L20 -4" stroke="#fff" strokeOpacity="0.07" strokeWidth="1" /> };
  return { size: 44, body: <path d="M44 0H0V44" fill="none" stroke="#fff" strokeOpacity="0.08" strokeWidth="1" /> };
}

/**
 * The ground of a hero with no photo, the brand's own colors with depth: a
 * gradient from `from` to `to`, a glow of `glow` from the top right and a
 * fainter one of `glow2` low on the left, a fine `pattern` ('grid', 'dots',
 * 'diagonal' or 'none') that fades out toward the words, and the template's
 * own `motif` (a Motif, or any drawing in currentColor) laid over the right.
 * The classic tone draws all of it quieter. It is a backdrop only: hidden from
 * readers, behind the hero's content, which sets `isolate` on its section.
 */
export function TypeGround({ from, to, glow, glow2, pattern = 'grid', motif = null, tone = 'bold', className = '' }) {
  const id = `tg${useId().replace(/[^a-z0-9]/gi, '')}`;
  const quiet = tone === 'classic';
  const tile = patternTile(pattern);
  const fade = 'linear-gradient(100deg, transparent 10%, rgba(0,0,0,0.55) 45%, #000 85%)';
  return (
    <div aria-hidden="true" className={`pointer-events-none absolute inset-0 -z-10 overflow-hidden ${className}`} style={{ background: `linear-gradient(135deg, ${from} 0%, ${to} 100%)` }}>
      <div className="absolute inset-0" style={{ background: `radial-gradient(70% 80% at 92% 0%, color-mix(in srgb, ${glow} ${quiet ? 30 : 58}%, transparent), transparent 72%)` }} />
      <div className="absolute inset-0" style={{ background: `radial-gradient(50% 60% at 0% 100%, color-mix(in srgb, ${glow2 || glow} ${quiet ? 14 : 28}%, transparent), transparent 72%)` }} />
      {pattern !== 'none' && (
        <svg className="absolute inset-0 h-full w-full" style={{ opacity: quiet ? 0.55 : 1, maskImage: fade, WebkitMaskImage: fade }}>
          <defs>
            <pattern id={id} width={tile.size} height={tile.size} patternUnits="userSpaceOnUse">
              {tile.body}
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill={`url(#${id})`} />
        </svg>
      )}
      {motif}
      {/* A soft shade at the foot, so the band settles onto the page below it rather than stopping flat. */}
      <div className="absolute inset-x-0 bottom-0 h-1/3" style={{ background: 'linear-gradient(to top, rgba(0,0,0,0.18), transparent)' }} />
    </div>
  );
}

/**
 * A large line drawing for the right of a type hero, in currentColor, so the
 * template colors it: 'chevrons' (nested roof lines), 'rings' (circles spreading
 * from the right edge, as air or sound does) or 'arcs' (fine arcs from the top
 * right corner, as an engraved certificate's). `accent` colors one line of it.
 */
export function Motif({ kind = 'rings', className = '', accent = null, strokeWidth = 1.25, fade = false }) {
  // `fade` lets the drawing die away toward the left, so lines that run under the words end softly, not cut.
  const mask = fade ? { maskImage: 'linear-gradient(to right, transparent 0%, #000 55%)', WebkitMaskImage: 'linear-gradient(to right, transparent 0%, #000 55%)' } : undefined;
  const common = { 'aria-hidden': true, fill: 'none', stroke: 'currentColor', className: `absolute ${className}`, style: mask };
  if (kind === 'chevrons') {
    return (
      <svg viewBox="0 0 640 640" preserveAspectRatio="xMaxYMax meet" {...common}>
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <path
            key={i}
            d={`M-20 ${380 + i * 64} L320 ${110 + i * 64} L660 ${380 + i * 64}`}
            strokeWidth={i === 1 && accent ? strokeWidth * 2.4 : strokeWidth * (i === 0 ? 2.4 : 1)}
            stroke={i === 1 && accent ? accent : 'currentColor'}
            strokeLinejoin="miter"
            strokeOpacity={i === 1 && accent ? 0.6 : 1 - i * 0.11}
          />
        ))}
      </svg>
    );
  }
  if (kind === 'arcs') {
    return (
      <svg viewBox="0 0 640 640" preserveAspectRatio="xMaxYMin meet" {...common}>
        {Array.from({ length: 11 }, (_, i) => (
          <circle key={i} cx="640" cy="0" r={110 + i * 52} strokeWidth={i === 3 && accent ? strokeWidth * 1.6 : strokeWidth} stroke={i === 3 && accent ? accent : 'currentColor'} strokeOpacity={i === 3 && accent ? 0.45 : 1 - i * 0.07} />
        ))}
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 640 640" preserveAspectRatio="xMaxYMid meet" {...common}>
      {Array.from({ length: 9 }, (_, i) => (
        <circle key={i} cx="640" cy="320" r={90 + i * 66} strokeWidth={i === 2 && accent ? strokeWidth * 2 : strokeWidth} stroke={i === 2 && accent ? accent : 'currentColor'} strokeOpacity={i === 2 && accent ? 0.7 : 1 - i * 0.09} />
      ))}
    </svg>
  );
}
