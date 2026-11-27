/**
 * The splash screen lives in index.html (it paints before any script). This hides it once the prices are in,
 * but never sooner than 900 ms after the page started (no flash) and never later than 4 s (slow API).
 */
const MIN_MS = 900;
const MAX_MS = 4000;
let done = false;

export function hideSplash() {
  if (done) return;
  done = true;
  const el = document.getElementById('splash');
  if (!el) return;
  const start = (window as unknown as { __splashStart?: number }).__splashStart ?? 0;
  const wait = Math.max(0, MIN_MS - (performance.now() - start));
  window.setTimeout(() => {
    el.classList.add('gone');
    window.setTimeout(() => el.remove(), 600);
  }, wait);
}

export function startSplashFallback() {
  window.setTimeout(hideSplash, MAX_MS);
}
