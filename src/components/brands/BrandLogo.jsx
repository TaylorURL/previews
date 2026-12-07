import { logoStands } from '../../utils/brands/BrandFactUtility.js';
import { hexOr, luminance } from '../../utils/colors/ColorUtility.js';

// How much of a mark has to survive on a ground for it to be drawn there in its
// own colors; below this it is drawn as its one-color cut.
const READS = 0.75;
// On its own ground a mark has to read nearly whole: one that loses more even there is a faint
// hairline (grey outlines round letters whose white fill was cut away with the ground), and its
// one-color cut in the page's ink reads better.
const OWN_READS = 0.85;

/** The logo sized by its shape, never boxed. `ground` is the color behind it; where too little
 * of the mark stands out there, its one-color cut is painted in `ink` (white on dark). */
export function BrandLogo({ b, className = '', textClass = '', scale = 1, ground = '#ffffff', ink = null }) {
  const brand = b.brand;
  // Marked so the layout check can tell a name set in type on purpose from a header missing its
  // logo.
  const name = <span data-logo-name="" className={`block font-heading text-[22px] font-bold leading-tight ${textClass}`}>{b.shortName}</span>;
  if (!brand.logo) return name;
  const backdrop = hexOr(ground, '#ffffff');
  // A mark that does not stand even on its own ground is in mid tones that sink everywhere: always
  // draw its cut.
  const own = logoStands(brand, backdrop) >= READS && logoStands(brand, hexOr(brand.logoGround, '#ffffff')) >= OWN_READS;
  if (!own && !brand.logoMono) return name;
  const src = own ? brand.logo : brand.logoMono;
  // On a pale tint, multiply the mark so the white at its rim does not stand off the ground as a
  // fringe.
  const pale = luminance(backdrop) >= 0.8 && backdrop.toLowerCase() !== '#ffffff';
  const hidden = own ? (pale ? 'mix-blend-multiply' : '') : 'opacity-0';
  let mark;
  if (brand.logoHeight) {
    const h = Math.round(brand.logoHeight * scale);
    mark = (
      <img
        data-logo=""
        className={`block h-[calc(var(--logo-h)*0.82)] w-auto max-w-[min(48vw,100%)] object-contain object-left sm:max-w-[min(62vw,100%)] lg:h-[var(--logo-h)] ${hidden} ${className}`}
        style={{ '--logo-h': `${h}px` }}
        src={src}
        alt={b.name}
        width={Math.round(brand.logoWidth * scale)}
        height={h}
      />
    );
  } else {
    mark = (
      <img
        data-logo=""
        className={`block h-auto max-h-[44px] w-auto object-contain object-left lg:max-h-[56px] ${hidden} ${className}`}
        style={{ maxWidth: `min(${Math.round((brand.logoWidth || 200) * scale)}px, 62vw)` }}
        src={src}
        alt={b.name}
      />
    );
  }
  if (!own) {
    // The cut sizes the box as the logo would and is hidden; the box is
    // painted in the ink and shows only through the cut's shape.
    const paint = ink || (luminance(backdrop) < 0.4 ? '#ffffff' : hexOr(brand.ink, '#14181f'));
    const cut = `url(${brand.logoMono}) center / contain no-repeat`;
    mark = (
      <span data-logo-cut="" className="block w-fit max-w-full" style={{ WebkitMask: cut, mask: cut, backgroundColor: paint }}>
        {mark}
      </span>
    );
  }
  if (!brand.logoName) return mark;
  // A symbol with no name in it carries the name beside it; a long name is set smaller so it fits
  // the header.
  const size = b.shortName.length > 24 ? 'text-[13px] leading-[1.15] lg:text-[16px]' : 'text-[17px] leading-[1.1] lg:text-[21px]';
  return (
    <span className="flex w-fit min-w-0 items-center gap-3">
      <span className="flex-none">{mark}</span>
      <span className={`block max-w-[15ch] font-heading font-bold sm:max-w-none ${size} ${textClass} whitespace-normal`}>
        {b.shortName}
      </span>
    </span>
  );
}

/** The logo when the business has one, its name set in type when it does not. */
export function Logo({ b, className = '', textClass = '', ground = '#ffffff' }) {
  return <BrandLogo b={b} className={className} textClass={`font-heading text-2xl ${textClass}`} ground={ground} />;
}
