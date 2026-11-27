/**
 * The splash screen lives in index.html (it paints before any script). This hides it once the prices are in,
 * but never sooner than 900 ms after the page started (no flash) and never later than 6 s (slow API).
 */
const MIN_MS = 900;      // index.html raises it to 4300 ms so the motion intro plays to the end
const MAX_MS = 6000;
let done = false;

export function hideSplash() {
  if (done) return;
  done = true;
  const el = document.getElementById('splash');
  if (!el) return;
  const w = window as unknown as { __splashStart?: number; __splashMin?: number };
  const wait = Math.max(0, (w.__splashMin ?? MIN_MS) - (performance.now() - (w.__splashStart ?? 0)));
  window.setTimeout(() => {
    el.classList.add('gone');
    window.setTimeout(() => el.remove(), 600);
  }, wait);
}

export function startSplashFallback() {
  window.setTimeout(hideSplash, MAX_MS);
}
