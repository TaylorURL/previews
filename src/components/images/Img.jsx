import { pic } from '../../utils/brands/BrandUtility.js';

/** A responsive image from a brand file path or an Unsplash URL. */
export function Img({ src, alt = '', sizes = '100vw', className, eager = false, ...rest }) {
  const { src: url, srcSet } = pic(src);
  // A business with no photo for this slot draws nothing here. Without this an
  // <img> with no src renders as a broken picture on every template.
  if (!url) return null;
  return (
    <img
      {...rest}
      className={className}
      src={url}
      srcSet={srcSet}
      sizes={srcSet ? sizes : undefined}
      alt={alt}
      loading={eager ? 'eager' : 'lazy'}
      fetchPriority={eager ? 'high' : undefined}
      decoding="async"
    />
  );
}
