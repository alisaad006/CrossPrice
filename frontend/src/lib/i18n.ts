/**
 * English / Arabic (1 Dec 2026). The English sentence is the key: t('Find a phone') returns it in Arabic when Arabic
 * is chosen (src/lib/ar.ts), or the English itself when a sentence has no translation yet, so nothing ever shows a
 * missing key. {name} placeholders are filled from `vars`: t('{n} phones', { n: 12 }).
 * The choice is kept in localStorage and sets <html lang dir>, so the whole page reads right to left in Arabic.
 */
import { useSyncExternalStore } from 'react';
import { AR } from './ar';

export type Lang = 'en' | 'ar';
const KEY = 'crossprice-lang';
const listeners = new Set<() => void>();

function saved(): Lang {
  try {
    const v = localStorage.getItem(KEY);
    if (v === 'ar' || v === 'en') return v;
  } catch {
    /* storage blocked */
  }
  return 'en';
}

let current: Lang = saved();

export const getLang = (): Lang => current;
export const isAr = () => current === 'ar';

/** <html lang="ar" dir="rtl"> or <html lang="en" dir="ltr">. */
export function applyLang() {
  if (typeof document === 'undefined') return;
  document.documentElement.lang = current;
  document.documentElement.dir = current === 'ar' ? 'rtl' : 'ltr';
}

export function setLang(lang: Lang) {
  current = lang;
  try {
    localStorage.setItem(KEY, lang);
  } catch {
    /* storage blocked */
  }
  applyLang();
  listeners.forEach((f) => f());
}

/** Re-renders the component when the language changes. */
export function useLang(): Lang {
  return useSyncExternalStore(
    (f) => {
      listeners.add(f);
      return () => listeners.delete(f);
    },
    getLang,
    getLang,
  );
}

export function t(en: string, vars?: Record<string, string | number>): string {
  let s = current === 'ar' ? AR[en] ?? en : en;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}

/** Dates: Arabic month names with Latin digits (prices and dates read the same in both languages). */
export const dateLocale = () => (current === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB');
