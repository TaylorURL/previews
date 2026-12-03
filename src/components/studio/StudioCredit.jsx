/** Copies of taylorurl.com's Facebook Page and Instagram links; change them when those change.
 * The tags mark a visit from a preview's footer, and the Page's `?id=` must survive them. */
const STUDIO_FOLLOW = [
  { label: 'Facebook', href: 'https://www.facebook.com/profile.php?id=61591005089902' },
  { label: 'Instagram', href: 'https://www.instagram.com/taylorwebdev/' },
].map(({ label, href }) => {
  const url = new URL(href);
  url.searchParams.set('utm_source', 'preview');
  url.searchParams.set('utm_medium', 'footer');
  url.searchParams.set('utm_campaign', 'follow');
  return { label, href: url.toString() };
});

/** The studio's credit on the copyright line, in that line's size and ink. Drawn only on a
 * preview, never on a sample or a site live in its owner's name. */
export function StudioCredit({ b }) {
  if (!b.preview) return null;
  return (
    <span className="mt-1 block">
      Designed by TaylorURL
      {STUDIO_FOLLOW.map(({ label, href }) => (
        <span key={label}>
          {' · '}
          <a href={href} target="_blank" rel="noopener" className="underline underline-offset-2">
            {label}
          </a>
        </span>
      ))}
    </span>
  );
}
