import { useEffect } from 'react';

const SITE = 'CrossPrice';

/** Sets the browser tab title for the current page, e.g. "Compare · CrossPrice". */
export function usePageTitle(title?: string | null) {
  useEffect(() => {
    document.title = title ? `${title} · ${SITE}` : `${SITE}: compare phone prices on Amazon.eg and Noon`;
  }, [title]);
}
