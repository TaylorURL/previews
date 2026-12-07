import { BadgeCheck, Languages as LanguagesIcon, Phone } from 'lucide-react';
import { highlightIcon, initialsOf, str } from '../../utils/brands/BrandFactUtility.js';
import { Img } from '../images/Img.jsx';

/** Sites whose names are not written as their address is. */
const SITE_NAMES = { linkedin: 'LinkedIn', youtube: 'YouTube', tiktok: 'TikTok' };

/** An item naming only a page ('Facebook: facebook.com/…') becomes a link under its label;
 * a bare address is named for its site, so a long one does not break mid-word. */
function pageOf(item) {
  const m = String(item).match(/^(?:([^:]{1,80}):\s*)?((?:https?:\/\/)?(?:www\.)?([\w-]+)(?:\.[\w-]+)+\/\S*)$/i);
  if (!m) return null;
  const site = m[3].toLowerCase();
  let label = m[1]?.trim();
  let address = m[2];
  // A page named in brackets after whom it belongs to ('Carl Manchaca, CEO (LinkedIn: …)') links
  // the name, so the bracket is not left open.
  const aside = label?.match(/^(.+?)\s*\([^()]*$/);
  if (aside && address.endsWith(')')) {
    label = aside[1];
    address = address.slice(0, -1);
  }
  label = label || SITE_NAMES[site] || site[0].toUpperCase() + site.slice(1);
  return { label, href: /^https?:\/\//i.test(address) ? address : `https://${address}` };
}

/** About how many lines a fact's card stands in a third of the page: its heading, its text and each item. */
function factLines(fact) {
  const lines = (s) => Math.ceil(String(s).length / 40);
  return 3 + (fact.text ? lines(fact.text) : 0) + (fact.items ?? []).reduce((n, item) => n + lines(item) + 0.5, 0);
}

/** What their own site tells a customer that no template section holds (licenses, payment,
 * warranties), so the preview drops nothing. Three newspaper columns above the footer. */
export function Facts({ b, title }) {
  const facts = (b.facts ?? []).filter((fact) => fact?.heading && (fact.text || fact.items?.length));
  if (!facts.length) return null;
  const rule = { borderColor: 'color-mix(in srgb, currentColor 18%, transparent)' };
  // Each fact goes to the shortest of three columns, so short cards leave no hole by a long one.
  const columns = [[], [], []];
  const heights = [0, 0, 0];
  for (const fact of facts) {
    const col = heights.indexOf(Math.min(...heights));
    columns[col].push(fact);
    heights[col] += factLines(fact) + 1;
  }
  return (
    // The container every template uses, so each block's left rule sits on the page margin.
    <section aria-label={`About ${b.name}`} className="mx-auto w-full max-w-page px-gutter">
      {/* Each block is a card on a wash of the ground it sits on, so the section reads as laid out
          rather than as loose text. */}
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

/** The highlights as a row of two to four: icon, title and line.
 * `styles`: { list, item, icon, title, text }. */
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

/** Phone lines as links with their labels, from phonesOf or extraPhonesOf. `icon` adds a
 * handset; `nowrap` keeps one row. `styles`: { list, item, label, number }. */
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

/** Licenses, certifications, memberships and carriers, each a label and a detail.
 * `styles`: { list, item, icon, label, detail }; `icon` is the lucide icon before each. */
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

/** The owner's photo (or initials without one), name, role and a line or two.
 * `styles`: { box, photo, initials, name, role, text }. */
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
