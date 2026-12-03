import { Quote } from 'lucide-react';
import { arr, sourceOf, str } from '../../utils/brands/BrandFactUtility.js';

export function Stars({ value = 5, size = 16, className = 'text-star' }) {
  const full = Math.round(value);
  return (
    <span className={`inline-flex gap-0.5 ${className}`} aria-label={`${value} out of 5 stars`}>
      {[0, 1, 2, 3, 4].map((i) => (
        <svg key={i} width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
          <path
            d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z"
            fill={i < full ? 'currentColor' : 'none'}
            stroke="currentColor"
            strokeWidth="1.2"
          />
        </svg>
      ))}
    </span>
  );
}

/**
 * Up to `max` reviews quoted word for word, each with its author, where it was
 * left, and its stars only when the review gives them. `styles`:
 * { list, item, mark, text, author, source }.
 */
export function ReviewQuotes({ reviews, max = 3, styles = {}, starClass = 'text-star', quoteMark = true }) {
  const items = arr(reviews).slice(0, max);
  if (!items.length) return null;
  const cols = items.length === 1 ? '' : items.length === 2 ? 'md:grid-cols-2' : 'md:grid-cols-2 lg:grid-cols-3';
  return (
    <ul className={`grid ${cols} ${styles.list || 'gap-5'}`}>
      {items.map((r, i) => (
        <li key={i} className={`flex min-w-0 flex-col ${styles.item || ''}`}>
          <figure className="m-0 flex flex-1 flex-col">
            {(quoteMark || Number(r.rating) > 0) && (
              <span className="flex items-center justify-between gap-3">
                {quoteMark ? <Quote size={26} className={styles.mark || 'opacity-25'} aria-hidden="true" /> : <span />}
                {Number(r.rating) > 0 && <Stars value={Math.min(5, Number(r.rating))} size={14} className={starClass} />}
              </span>
            )}
            <blockquote className={`m-0 mb-6 flex-1 ${quoteMark || Number(r.rating) > 0 ? 'mt-4' : ''} ${styles.text || ''}`}>&ldquo;{str(r.text)}&rdquo;</blockquote>
            <figcaption className={`mt-auto ${styles.author || ''}`}>
              {str(r.author) && <span className="font-semibold">{r.author}</span>}
              {str(r.author) && sourceOf(r) && <span className={styles.source || 'opacity-70'}> &middot; </span>}
              {sourceOf(r) && <span className={styles.source || 'opacity-70'}>{sourceOf(r)}</span>}
            </figcaption>
          </figure>
        </li>
      ))}
    </ul>
  );
}

/** The Google rating as a badge: the figure, its stars and the count. `styles`: { box, value, count }. */
export function RatingBadge({ b, styles = {}, starClass = 'text-star', size = 16 }) {
  if (!b?.rating || !b?.reviewCount) return null;
  return (
    <div className={`flex items-center ${styles.box || 'gap-3.5'}`}>
      <strong className={`leading-none ${styles.value || ''}`}>{Number(b.rating).toFixed(1)}</strong>
      <span className="grid gap-1">
        <Stars value={Number(b.rating)} size={size} className={starClass} />
        <span className={styles.count || ''}>{Number(b.reviewCount).toLocaleString('en-US')} Google reviews</span>
      </span>
    </div>
  );
}

/* ------------------------------------------------------------ type hero */
