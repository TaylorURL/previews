import { logoStands } from '../../utils/brands/BrandFactUtility.js';
import { hexOr, luminance } from '../../utils/colors/ColorUtility.js';

// How much of a mark has to survive on a ground for it to be drawn there in its
// own colors; below this it is drawn as its one-color cut.
const READS = 0.75;

/**
 * The logo, sized by its shape rather than squeezed into a box: the build
 * writes logoHeight (and logoWidth, logoRatio) from the file, so a badge is
 * drawn taller than a long wordmark and neither is centered inside empty
 * space. A brand file from before that keeps its width as a ceiling. The
 * header is 82% of the size on a phone.
 *
 * The logo never brings a box or a ground of its own: the build cuts its
 * background away, and the template's header and footer keep their own
 * colors. `ground` is the color behind the mark where it is drawn. Where
 * enough of the mark stands out from it, the mark is drawn in its own colors;
 * where it does not (a dark mark on a dark footer, a white mark on a white
 * header), its one-color cut (logoMono) is painted in the ink of that spot,
 * white on a dark ground and the brand's ink on a light one, unless `ink`
 * names another. A mark with no name in it (logoName) carries the name beside
 * it.
 */
export function BrandLogo({ b, className = '', textClass = '', scale = 1, ground = '#ffffff', ink = null }) {
  const brand = b.brand;
  // Marked so the layout check can tell a header that sets the name in type
  // from one that has no mark at all: a brand with no logo of its own is drawn
  // this way on purpose, and that is not a header missing its logo.
  const name = <span data-logo-name="" className={`block font-heading text-[22px] font-bold leading-tight ${textClass}`}>{b.shortName}</span>;
  if (!brand.logo) return name;
  const backdrop = hexOr(ground, '#ffffff');
  // A mark that does not stand even on the ground it was made for is set in
  // mid tones (gray letters beside an orange one) that sink into every
  // ground: on a dark footer they clear the bar yet look washed out beside the
  // cut the header draws. It is drawn as its cut wherever it goes.
  const own = logoStands(brand, backdrop) >= READS && logoStands(brand, hexOr(brand.logoGround, '#ffffff')) >= READS;
  if (!own && !brand.logoMono) return name;
  const src = own ? brand.logo : brand.logoMono;
  // On a pale tint, the white a mark carries at its rim (a keyline drawn for
  // a dark ground, a patch left from its own) is multiplied into the ground
  // rather than standing off it as a fringe; on white it is drawn as it is.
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
  // A symbol with no name in it carries the name beside it, set in type. On a
  // phone the name wraps onto a second line rather than being cut short; a
  // long name is set smaller, so its lines stay inside the header's height.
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
