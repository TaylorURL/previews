/** The subdomain names the business: a template's name is its sample, any other is a slug.
 * Off the real subdomains (Vercel preview, localhost), `?b=` names it. */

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

/** The page asked for, '' being home: a prerendered page names its own, a subdomain uses the
 * path, and a preview URL or localhost uses `?p=`. */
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
