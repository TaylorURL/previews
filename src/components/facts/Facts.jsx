import { BadgeCheck, Languages as LanguagesIcon, Phone } from 'lucide-react';
import { highlightIcon, initialsOf, str } from '../../utils/brands/BrandFactUtility.js';
import { Img } from '../images/Img.jsx';

/** Sites whose names are not written as their address is. */
const SITE_NAMES = { linkedin: 'LinkedIn', youtube: 'YouTube', tiktok: 'TikTok' };

/**
 * An item that only names where a page is ('Facebook: facebook.com/…'), as the
 * link it stands for under its own label, so it is not set out as a bare
 * address. A bare address ('facebook.com/SierraSmilesDentistryofPasadena') is
 * named for its site, as a long one would otherwise break mid-word.
 */
function pageOf(item) {
  const m = String(item).match(/^(?:([^:]{1,80}):\s*)?((?:https?:\/\/)?(?:www\.)?([\w-]+)(?:\.[\w-]+)+\/\S*)$/i);
  if (!m) return null;
  const site = m[3].toLowerCase();
  const label = m[1]?.trim() || SITE_NAMES[site] || site[0].toUpperCase() + site.slice(1);
  return { label, href: /^https?:\/\//i.test(m[2]) ? m[2] : `https://${m[2]}` };
}

/** About how many lines a fact's card stands in a third of the page: its heading, its text and each item. */
function factLines(fact) {
  const lines = (s) => Math.ceil(String(s).length / 40);
  return 3 + (fact.text ? lines(fact.text) : 0) + (fact.items ?? []).reduce((n, item) => n + lines(item) + 0.5, 0);
}

/**
 * What the business's own website says that no section of the template has a
 * place for: license numbers, certifications, affiliations, payment methods,
 * languages spoken, warranties, specials, policies, and the like. A preview
 * must not drop anything their current site tells a customer, so the routine
 * puts every such fact here rather than leaving it out.
 *
 *   "facts": [
 *     { "heading": "Licenses", "items": ["Texas Master Plumber M-12345"] },
 *     { "heading": "Payment", "text": "Cash, card and financing through ..." }
 *   ]
 *
 * It is a section of its own on the home page, just above the footer, in the
 * page's own colors. The footer stays the short list a local business needs:
 * name, contact, hours, a few links and the copyright line.
 *
 * The facts run down columns one after another, as a newspaper sets them, so a
 * long one and a short one side by side leave no hole under the short one.
 * Each sits behind a rule of its own and its items are marked as a list.
 *
 * A template may pass its own `title` (an eyebrow and heading in its idiom),
 * set above the cards inside the rule, so the block reads as a section of the
 * page rather than loose cards under the last one.
 */
export function Facts({ b, title }) {
  const facts = (b.facts ?? []).filter((fact) => fact?.heading && (fact.text || fact.items?.length));
  if (!facts.length) return null;
  const rule = { borderColor: 'color-mix(in srgb, currentColor 18%, transparent)' };
  // Each fact in turn goes to the shortest of three columns, so a long policy
  // beside two short notes leaves no hole under them and no card stands alone
  // in a row of its own.
  const columns = [[], [], []];
  const heights = [0, 0, 0];
  for (const fact of facts) {
    const col = heights.indexOf(Math.min(...heights));
    columns[col].push(fact);
    heights[col] += factLines(fact) + 1;
  }
  return (
    // The same container every template sets its own sections in, so the
    // rules down the left of each block stand on the page's margin rather
    // than outside it.
    <section aria-label={`About ${b.name}`} className="mx-auto w-full max-w-page px-gutter">
      {/* Three columns of their own on the desktop, each stacked down from the
          top. Below it the column wrappers step aside and the cards flow down
          two balanced columns instead. */}
      {/* Each block is a card on a wash of the ground it sits on, so the section reads as laid out
          rather than as loose text: no default bullets, and a list marked with its own rule. */}
      {title && (
        <div className="border-t pt-12" style={rule}>
          {title}
        </div>
      )}
      <div
        className={`${title ? '' : 'border-t pt-12 '}sm:columns-2 sm:gap-5 lg:grid lg:grid-cols-3 lg:items-start`}
        style={title ? undefined : rule}
      >
        {columns.filter((col) => col.length).map((col, i) => (
          <div key={i} className="contents lg:block lg:min-w-0">
            {col.map((fact) => (
              <div
                key={fact.heading}
                className="mb-5 min-w-0 break-inside-avoid rounded-2xl border p-5"
                style={{ ...rule, backgroundColor: 'color-mix(in srgb, currentColor 4%, transparent)' }}
              >
                <h2 className="font-heading text-[15px] font-bold uppercase tracking-[0.1em] opacity-100">{fact.heading}</h2>
                {fact.text && <p className="mt-2.5 text-[16px] leading-relaxed opacity-80">{fact.text}</p>}
                {fact.items?.length > 0 && (
                  // One column no wider than the card, so a long address in an item
                  // wraps inside it rather than stretching the list and its rules past it.
                  <ul className="mt-2.5 grid grid-cols-1 text-[16px] leading-relaxed opacity-80">
                    {fact.items.map((item) => {
                      const page = pageOf(item);
                      return (
                        <li key={item} className="break-words border-t py-1.5 first:border-0 first:pt-0 last:pb-0" style={rule}>
                          {page ? (
                            // Underlined and set heavier, so a card that only holds a link
                            // reads as one to follow rather than as a few loose words.
                            <a href={page.href} className="font-semibold underline underline-offset-4 hover:opacity-100" rel="noopener">
                              {page.label}
                            </a>
                          ) : (
                            item
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

const COLS_4 = { 1: '', 2: 'sm:grid-cols-2', 3: 'md:grid-cols-3', 4: 'sm:grid-cols-2 xl:grid-cols-4' };

/**
 * The highlights as a row of two to four, each an icon, a title and its line.
 * The template dresses each part through `styles`:
 * { list, item, icon, title, text }. `iconSize` sizes the icon.
 */
export function Highlights({ items, styles = {}, iconSize = 22, label = 'What sets us apart' }) {
  if (!items?.length) return null;
  return (
    <ul aria-label={label} className={`grid ${COLS_4[items.length] || COLS_4[4]} ${styles.list || 'gap-4'}`}>
      {items.map((h) => {
        const Icon = highlightIcon(h.icon || h.title);
        return (
          <li key={h.title} className={`flex min-w-0 gap-4 ${styles.item || ''}`}>
            <span className={`grid flex-none place-items-center ${styles.icon || ''}`}>
              <Icon size={iconSize} aria-hidden="true" />
            </span>
            <span className="block min-w-0">
              <span className={`block ${styles.title || 'font-semibold'}`}>{h.title}</span>
              {str(h.text) && <span className={`block ${styles.text || ''}`}>{h.text}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Phone lines as links, each with its label: "Español (512) 938-2043". `lines`
 * comes from phonesOf or extraPhonesOf. `styles`: { list, item, label, number }.
 * `icon` draws a handset before each line; `nowrap` keeps them on one row, for a bar.
 */
export function PhoneLines({ lines, styles = {}, icon = false, iconSize = 15, className = '', nowrap = false }) {
  if (!lines?.length) return null;
  return (
    <ul className={`flex ${nowrap ? 'flex-nowrap' : 'flex-wrap'} ${styles.list || 'gap-x-5 gap-y-1'} ${className}`}>
      {lines.map((p) => (
        <li key={p.number} className="min-w-0">
          <a href={p.href} className={`inline-flex min-h-[44px] flex-wrap items-center gap-x-2 no-underline ${styles.item || ''}`}>
            {icon && <Phone size={iconSize} className="flex-none" aria-hidden="true" />}
            {p.label && <span className={styles.label || 'opacity-75'}>{p.label}</span>}
            <span className={`whitespace-nowrap ${styles.number || 'font-semibold'}`}>{p.number}</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

/** The languages spoken, on one line behind a languages icon: "English · Spanish". */
export function Languages({ items, className = '', iconSize = 15 }) {
  if (!items?.length) return null;
  return (
    <p className={`inline-flex items-center gap-2 ${className}`}>
      <LanguagesIcon size={iconSize} className="flex-none" aria-hidden="true" />
      <span>
        <span className="sr-only">Languages spoken: </span>
        {items.join(' · ')}
      </span>
    </p>
  );
}

/**
 * Licenses, certifications, memberships and carriers, each its label and its
 * detail ("State Bar of Texas", "Licensed since 2004"). `styles`:
 * { list, item, icon, label, detail }. `icon` is the lucide icon before each.
 */
export function Credentials({ items, styles = {}, icon: Icon = BadgeCheck, iconSize = 18 }) {
  if (!items?.length) return null;
  return (
    <ul className={`grid ${styles.list || 'gap-3'}`}>
      {items.map((c) => (
        <li key={`${c.label}|${c.detail || ''}`} className={`flex min-w-0 items-start gap-3 ${styles.item || ''}`}>
          {Icon && <Icon size={iconSize} className={`mt-0.5 flex-none ${styles.icon || ''}`} aria-hidden="true" />}
          <span className="block min-w-0">
            <span className={`block break-words ${styles.label || 'font-semibold'}`}>{c.label}</span>
            {str(c.detail) && <span className={`block break-words ${styles.detail || 'opacity-75'}`}>{c.detail}</span>}
          </span>
        </li>
      ))}
    </ul>
  );
}

const STEP_COLS = { 2: 'md:grid-cols-2', 3: 'md:grid-cols-3', 4: 'md:grid-cols-2 xl:grid-cols-4', 5: 'md:grid-cols-3 xl:grid-cols-5' };

/** How working with the business goes, as numbered steps. `styles`: { list, item, number, title, text }. */
export function Steps({ items, styles = {} }) {
  if (!items?.length) return null;
  return (
    <ol className={`grid ${STEP_COLS[items.length] || ''} ${styles.list || 'gap-x-6 gap-y-8'}`}>
      {items.map((s, i) => (
        <li key={s.title} className={`min-w-0 ${styles.item || ''}`}>
          <span aria-hidden="true" className={`block ${styles.number || ''}`}>
            {String(i + 1).padStart(2, '0')}
          </span>
          <h3 className={styles.title || ''}>{s.title}</h3>
          {str(s.text) && <p className={styles.text || ''}>{s.text}</p>}
        </li>
      ))}
    </ol>
  );
}

/**
 * The owner or founding partner: their photo, or their initials where there is
 * none, with their name, role and a line or two. `styles`:
 * { box, photo, initials, name, role, text }.
 */
export function Owner({ owner, styles = {}, sizes = '200px' }) {
  if (!owner) return null;
  return (
    <figure className={`m-0 flex min-w-0 ${styles.box || 'items-start gap-5'}`}>
      {owner.image ? (
        <Img src={owner.image} alt={owner.imageAlt || owner.name} sizes={sizes} className={`flex-none object-cover object-top ${styles.photo || 'h-20 w-20 rounded-full'}`} />
      ) : (
        <span aria-hidden="true" className={`grid flex-none place-items-center ${styles.initials || 'h-20 w-20 rounded-full'}`}>
          {initialsOf(owner.name)}
        </span>
      )}
      <figcaption className="min-w-0">
        <span className={`block ${styles.name || 'font-semibold'}`}>{owner.name}</span>
        {str(owner.role) && <span className={`block ${styles.role || ''}`}>{owner.role}</span>}
        {str(owner.text) && <span className={`block ${styles.text || ''}`}>{owner.text}</span>}
      </figcaption>
    </figure>
  );
}
