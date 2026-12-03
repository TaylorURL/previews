import { useEffect } from 'react';
import { counts, recordView } from './services/visits/VisitService.js';
import PreviewBar from './components/previews/PreviewBar.jsx';
import { TEMPLATES } from './utils/templates/TemplateUtility.js';

export default function App({ brand, path = '' }) {
  useEffect(() => {
    if (!brand) return;
    document.title = `${brand.name} | ${brand.town}, ${brand.state}`;
    recordView(brand);
    // The behaviour tracker is its own small file, fetched once the page is
    // idle, so the first frame never waits on it and samples never load it.
    if (!counts(brand)) return;
    const later = window.requestIdleCallback || ((fn) => setTimeout(fn, 1500));
    later(() => import('./services/visits/VisitTrackingService.js').then(({ track }) => track(brand, path)).catch(() => {}));
  }, [brand, path]);

  if (!brand) {
    return (
      <main className="mx-auto my-[20vh] max-w-md px-4 text-center font-sans">
        <h1 className="text-2xl font-semibold">Nothing Here Yet</h1>
        <p className="mt-2 text-neutral-600">This address does not have a site on it.</p>
        <a className="mt-4 inline-block rounded-md bg-neutral-900 px-5 py-3 text-white" href="https://www.taylorurl.com">
          Visit TaylorURL
        </a>
      </main>
    );
  }

  const Template = TEMPLATES[brand.template]?.default;
  return (
    <>
      {brand.preview && <PreviewBar b={brand} />}
      <Template b={brand} path={path} />
    </>
  );
}
