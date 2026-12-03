/**
 * Which business a request is dressed as.
 *
 * The subdomain names it. A template's name (plumbing, roofing, salon...) is
 * that template's own sample business; any other label is a prospect's slug, a file in
 * src/brands, as in wedgeworthplumbing.taylorurl.com. Anywhere else - a
 * Vercel preview URL, localhost - `?b=` names it instead.
 */

// Each brand file is its own chunk, fetched only by the page that is dressed in
// it, so a page carries one business rather than every business on the list.
const brands = import.meta.glob('../../brands/*.json', { import: 'default' });

export const SLUGS = Object.keys(brands).map((path) => path.split('/').pop().slice(0, -5));

// Each template's sample business is the brand file named sample-<template>,
// and it answers at <template>.taylorurl.com.
export const SAMPLES = Object.fromEntries(
  SLUGS.filter((slug) => slug.startsWith('sample-')).map((slug) => [slug.slice(7), slug]),
);

export function resolveSlug(location = window.location) {
  if (window.__SLUG__) return window.__SLUG__;
  const label = location.hostname.split('.')[0];
  const asked = new URLSearchParams(location.search).get('b');
  const pick = SAMPLES[label] || label;
  if (brands[`../../brands/${pick}.json`]) return pick;
  if (asked && brands[`../../brands/${SAMPLES[asked] || asked}.json`]) return SAMPLES[asked] || asked;
  return null;
}

/**
 * Which page of the business's site is asked for, '' being the home page. A
 * prerendered page names its own; on a subdomain it is the address path; on a
 * preview URL or localhost `?p=` names it.
 */
export function resolvePath(location = window.location) {
  if (typeof window.__PATH__ === 'string') return window.__PATH__;
  const asked = new URLSearchParams(location.search).get('p');
  if (asked != null) return asked.replace(/^\/+|\/+$/g, '');
  return location.pathname.replace(/^\/+|\/+$/g, '').replace(/\.html$/, '');
}

export async function loadBrand(slug) {
  const load = brands[`../../brands/${slug}.json`];
  return load ? { slug, ...(await load()) } : null;
}
