import {
  Anchor,
  Award,
  BadgeCheck,
  Banknote,
  Briefcase,
  Building2,
  Calculator,
  CalendarCheck,
  Check,
  Clock,
  FileText,
  Flame,
  Gauge,
  Gavel,
  GraduationCap,
  Hammer,
  Handshake,
  Heart,
  House,
  KeyRound,
  Languages as LanguagesIcon,
  Leaf,
  MapPin,
  Phone,
  Scale,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Star,
  Thermometer,
  Toothbrush,
  Truck,
  Users,
  Wrench,
  Zap,
} from 'lucide-react';
import { hexOr, luminance } from '../colors/ColorUtility.js';
import { telHref } from './BrandUtility.js';

export const arr = (v) => (Array.isArray(v) ? v : []);
export const str = (v) => (typeof v === 'string' ? v.trim() : '');
const digits = (v) =>
  String(v || '')
    .replace(/\D/g, '')
    .replace(/^1(?=\d{10}$)/, '');

/** How much of the logo survives on `ground` (0 to 1), read off the build's logoReads.
 * Older brand files read only on a ground close to the one the logo was made for. */
export function logoStands(brand, ground) {
  const level = brand.logoReads;
  if (!Array.isArray(level) || level.length < 2) {
    return Math.abs(luminance(ground) - luminance(hexOr(brand.logoGround, '#ffffff'))) <= 0.25 ? 1 : 0;
  }
  // The ground as the gray the build tried the mark on: its luma, as an image
  // library turns a color picture gray.
  const gray = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hexOr(hex, '#ffffff').slice(i, i + 2), 16) / 255);
    return (0.299 * r + 0.587 * g + 0.114 * b) * (level.length - 1);
  };
  const at = gray(ground);
  const i = Math.min(level.length - 2, Math.floor(at));
  // A mark made for white or black reads in full only there: a ground between it and the next
  // gray is held to that gray, since its pale or dark tints vanish just off it.
  const drawn = gray(brand.logoGround);
  const native = Math.abs(drawn - Math.round(drawn)) < 0.01 ? Math.round(drawn) : -1;
  if (native === i + 1 && at < native - 0.01) return level[i];
  if (native === i && at > native + 0.01) return level[i + 1];
  return level[i] + (level[i + 1] - level[i]) * (at - i);
}

/** How the home page opens: "photo", "split" or "type" (no photo). With no style named, a brand
 * with a photo opens with `fallback`; a brand with no photo always opens with type. */
export function heroStyleOf(b, fallback = 'split') {
  if (!b?.hero?.image) return 'type';
  if (['photo', 'split', 'type'].includes(b.heroStyle)) return b.heroStyle;
  return fallback;
}

/** "bold" (heavy type, tight tracking, strong color) unless the brand says "classic" (lighter, roomier, quieter). */
export function toneOf(b) {
  return b?.tone === 'classic' ? 'classic' : 'bold';
}

/** Up to four things that set the business apart: [{ title, text, icon }]. */
export function highlightsOf(b) {
  return arr(b?.highlights)
    .filter((h) => h && str(h.title))
    .slice(0, 4);
}

/** Every phone line, the main one first: [{ label, number, href, main }]. A labelled line with
 * the main number only labels it, so it is not listed twice. */
export function phonesOf(b) {
  const main = { label: '', number: str(b?.phone), main: true };
  const extra = [];
  const seen = new Set([digits(main.number)]);
  for (const p of arr(b?.phones)) {
    const number = str(p?.number);
    const label = str(p?.label);
    const key = digits(number);
    if (key.length < 7) continue;
    if (key === digits(main.number)) {
      if (label && !main.label) main.label = label;
      continue;
    }
    if (seen.has(key)) continue;
    seen.add(key);
    extra.push({ label, number, main: false });
  }
  return [main, ...extra].filter((p) => p.number).map((p) => ({ ...p, href: telHref(p.number) }));
}

/** A line's label when it says something ("Español", "After hours"), not "Main" or "Phone". */
export function telling(label) {
  return /^(main|phone|office|call|tel|telephone|number)$/i.test(str(label)) ? '' : str(label);
}

/** The labelled lines beyond the main phone. */
export const extraPhonesOf = (b) => phonesOf(b).filter((p) => !p.main);

/** The languages the business serves customers in: ["English", "Spanish"]. */
export function languagesOf(b) {
  return arr(b?.languages).map(str).filter(Boolean);
}

/** Reviews quoted word for word: [{ author, text, source, rating }]. A testimonial may have no
 * author; it is then credited to where it was left. */
export function reviewsOf(b) {
  return arr(b?.reviews).filter((r) => r && str(r.text) && (str(r.author) || sourceOf(r)));
}

/** Licenses, certifications, memberships, carriers: [{ label, detail }]. */
export function credentialsOf(b) {
  return arr(b?.credentials).filter((c) => c && str(c.label));
}

/** How working with the business goes, two to five steps: [{ title, text }]. */
export function stepsOf(b) {
  const steps = arr(b?.steps).filter((s) => s && str(s.title));
  return steps.length >= 2 ? steps.slice(0, 5) : [];
}

/** The owner or founding partner: { name, role, text, image }, or null. */
export function ownerOf(b) {
  const o = b?.owner;
  return o && typeof o === 'object' && str(o.name) ? o : null;
}

/** Up to two initials for a name, past an honorific or "The": "David Salazar" is "DS". */
export function initialsOf(name) {
  return String(name || '')
    .replace(/^(the|dr|mr|mrs|ms|mx)\.?\s+/i, '')
    .split(/[\s&,-]+/)
    .filter((w) => /^[a-z0-9]/i.test(w))
    .map((w) => w[0].toUpperCase())
    .slice(0, 2)
    .join('');
}

/** Where a review was left, as a reader would say it: "Google review", "Website testimonial". */
export function sourceOf(review) {
  const s = str(review?.source) || str(review?.where);
  if (!s) return '';
  if (/their site|our site|website|own site/i.test(s)) return 'Website testimonial';
  if (/^(google|facebook|yelp|nextdoor|angi|bbb|houzz|thumbtack|homeadvisor|avvo)$/i.test(s)) return `${s[0].toUpperCase()}${s.slice(1)} review`;
  return s;
}

/** The icon a highlight's word (or else its title) stands for; anything unknown is a check. */
const HIGHLIGHT_ICONS = [
  [/famil|owner|people|user|team|crew|staff|veteran|local.?own/, Users],
  [/award|medal|trophy|best|winner|top.?rated/, Award],
  [/insur|shield|warrant|guarant|protect|safe|bond/, ShieldCheck],
  [/language|spanish|espa|bilingual|habla/, LanguagesIcon],
  [/clock|time|fast|quick|hour|24|emergenc|same.?day|prompt|open/, Clock],
  [/star|rating|review|rated/, Star],
  [/map|local|location|area|town|pin|region|nearby|county/, MapPin],
  [/price|money|dollar|cost|financ|pay|afford|free|quote|estimate|fee/, Banknote],
  [/calendar|schedul|appoint|book/, CalendarCheck],
  [/tool|wrench|repair|service|fix|maint/, Wrench],
  [/home|house|residen/, House],
  [/leaf|eco|green|lawn|garden|tree|plant|organic/, Leaf],
  [/heart|care|love|kind|compassion|patient/, Heart],
  [/phone|call/, Phone],
  [/truck|van|fleet|mobile|deliver|tow/, Truck],
  [/hand|trust|honest|relationship|partner|integrity/, Handshake],
  [/gavel|trial|verdict|court|litigat/, Gavel],
  [/scale|law|legal|justice|attorney|case/, Scale],
  [/building|commercial|office|business|industr/, Building2],
  [/hammer|build|construct|craft/, Hammer],
  [/spark|clean|quality|detail|premium/, Sparkles],
  [/zap|power|electric|bolt|energy|generator/, Zap],
  [/thermo|temperat|hvac|air/, Thermometer],
  [/flame|heat|fire|furnace/, Flame],
  [/snow|cool|cold/, Snowflake],
  [/graduat|educat|degree|school|train|experien|year|since/, GraduationCap],
  [/calcul|tax|account|cpa|bookkeep|audit/, Calculator],
  [/key|title|closing|escrow|deed/, KeyRound],
  [/file|document|paper|form|contract/, FileText],
  [/briefcase|career|professional/, Briefcase],
];
/** The icon names the copy writer picks from (scripts/services/copy/CopyService.py ICONS), each its own drawing. */
const ICON_NAMES = {
  family: Users,
  users: Users,
  language: LanguagesIcon,
  clock: Clock,
  calendar: CalendarCheck,
  shield: ShieldCheck,
  award: Award,
  badge: BadgeCheck,
  wrench: Wrench,
  leaf: Leaf,
  home: House,
  building: Building2,
  truck: Truck,
  phone: Phone,
  dollar: Banknote,
  star: Star,
  heart: Heart,
  map: MapPin,
  check: Check,
  hammer: Hammer,
  tooth: Toothbrush,
  scale: Scale,
  calculator: Calculator,
  spark: Sparkles,
  anchor: Anchor,
  gauge: Gauge,
};
export function highlightIcon(word) {
  const w = String(word || '').trim().toLowerCase();
  if (ICON_NAMES[w]) return ICON_NAMES[w];
  for (const [re, Icon] of HIGHLIGHT_ICONS) if (re.test(w)) return Icon;
  return BadgeCheck;
}
