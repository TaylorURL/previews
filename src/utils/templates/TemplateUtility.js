/** Each template view is keyed by its folder ("realestate"). A view may export `pages(b)`: the
 * paths beyond the home page, each prerendered and served at <slug>.taylorurl.com/<path>. */

const modules = import.meta.glob('../../views/templates/*/*View.jsx', { eager: true });

export const TEMPLATES = Object.fromEntries(
  Object.entries(modules).map(([file, module]) => [file.split('/').at(-2), module]),
);

/** Every path a business's site has, the home page first. */
export function pathsFor(brand) {
  const extra = TEMPLATES[brand?.template]?.pages?.(brand) ?? [];
  return ['', ...extra.filter((path) => path && /^[a-z0-9-]+(\/[a-z0-9-]+)*$/.test(path))];
}
