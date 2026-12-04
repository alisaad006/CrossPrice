/**
 * Search words (4 Dec 2026). Visitors type in Arabic, English or Franco, and often without spaces:
 * "ايفون 16", "سامسونج a56", "ماك بوك اير", "iphone16", "٢٥٦ جيجا". The catalog is in English, so every word is
 * turned into the catalog's words first; a product matches when every word is found in its name.
 */
import type { Kind } from './kind';

/** Arabic (and Franco) words people type -> the catalog's English words. Keys are normalized (see `norm`). */
const WORDS: Record<string, string> = {
  // phone brands and lines
  ايفون: 'iphone', ايفونات: 'iphone', افون: 'iphone', ابل: 'apple', ابيل: 'apple',
  سامسونج: 'samsung', سامسونغ: 'samsung', جالاكسي: 'galaxy', جلاكسي: 'galaxy', جالكسي: 'galaxy',
  شاومي: 'xiaomi', شاومى: 'xiaomi', ريدمي: 'redmi', ريدمى: 'redmi', بوكو: 'poco', نوت: 'note',
  اوبو: 'oppo', هواوي: 'huawei', هواوى: 'huawei', هونر: 'honor', ريلمي: 'realme', ريلمى: 'realme',
  فيفو: 'vivo', انفينكس: 'infinix', انفنكس: 'infinix', تكنو: 'tecno', نوكيا: 'nokia', موتورولا: 'motorola',
  // laptop brands and lines
  لينوفو: 'lenovo', ديل: 'dell', ايسر: 'acer', اسوس: 'asus', ازوس: 'asus',
  ماك: 'macbook', ماكبوك: 'macbook', بوك: 'book', اير: 'air', ثينك: 'think', ثينكباد: 'thinkpad',
  ايديا: 'idea', ايدياباد: 'ideapad', ليجن: 'legion', ليجيون: 'legion', فيكتوس: 'victus', فيفوبوك: 'vivobook',
  نيترو: 'nitro', تاف: 'tuf', روج: 'rog',
  // words around the model
  برو: 'pro', ماكس: 'max', بلس: 'plus', الترا: 'ultra', ميني: 'mini', لايت: 'lite', اس: 's', اي: 'a',
  جيجا: 'gb', جيجابايت: 'gb', جيجابايتس: 'gb', تيرا: 'tb', رام: 'ram',
};

/** Words that only say what kind of product it is: they decide the page, not the match. */
const PHONE_WORDS = new Set(['موبايل', 'موبايلات', 'تليفون', 'تليفونات', 'فون', 'phone', 'phones', 'mobile', 'mobiles', 'smartphone']);
const LAPTOP_WORDS = new Set(['لابتوب', 'لابتوبات', 'لاب', 'لابات', 'laptop', 'laptops', 'notebook', 'macbook']);
const LAPTOP_HINTS = new Set(['lenovo', 'dell', 'hp', 'acer', 'asus', 'msi', 'macbook', 'thinkpad', 'ideapad', 'legion', 'loq',
  'victus', 'omen', 'pavilion', 'probook', 'elitebook', 'vivobook', 'zenbook', 'tuf', 'rog', 'nitro', 'aspire', 'inspiron',
  'latitude', 'vostro', 'xps', 'yoga', 'thinkbook', 'rtx', 'gtx', 'ryzen', 'intel', 'core', 'i3', 'i5', 'i7', 'i9', 'ultra',
  'matebook', 'magicbook']);

/** Lower case, Arabic letter forms unified (أ إ آ -> ا, ة -> ه, ى -> ي), Arabic-Indic digits -> 0-9. */
export function norm(s: string): string {
  return s
    .toLowerCase()
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06f0))
    .replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[ً-ٟـ]/g, '');
}

/** The words of a search in the catalog's language: "ايفون16 برو" -> ["iphone", "16", "pro"]. */
export function searchWords(q: string): string[] {
  const out: string[] = [];
  const spaced = norm(q)
    .replace(/اتش ?بي|اتش/g, 'hp').replace(/ام ?اس ?اي/g, 'msi')
    .replace(/([a-z؀-ۿ])(\d)/g, '$1 $2')            // iphone16 -> iphone 16, a56 stays (one letter + digits: see below)
    .replace(/(\d)(gb|tb|جيجا|تيرا)\b/g, '$1 $2')              // 256gb -> 256 gb
    .replace(/[^\p{L}\p{N}+]+/gu, ' ');
  for (let w of spaced.split(' ').filter(Boolean)) {
    if (w.startsWith('ال') && w.length > 4 && WORDS[w.slice(2)]) w = w.slice(2);   // "الايفون"
    if (PHONE_WORDS.has(w) || LAPTOP_WORDS.has(w) && w !== 'macbook') continue;
    if (w === 'gb' || w === 'tb') continue;                    // "256 gb": the number is enough
    out.push(WORDS[w] ?? w);
  }
  // one letter split from its number by the step above ("a 56", "s 25") belongs to it: Galaxy A56, Galaxy S25
  const joined: string[] = [];
  for (const w of out) {
    const prev = joined[joined.length - 1];
    if (prev && /^[a-z]$/.test(prev) && /^\d+$/.test(w)) joined[joined.length - 1] = prev + w;
    else joined.push(w);
  }
  return joined;
}

/** Every search word is in the product's text (also written without spaces: "a 56" finds "A56"). */
export function matchesSearch(text: string, words: string[]): boolean {
  const hay = norm(text);
  const tight = hay.replace(/\s+/g, '');
  return words.every((w) => hay.includes(w) || tight.includes(w));
}

/** Which catalog a search from the home page should open: a laptop word or laptop maker -> laptops. */
export function kindOfSearch(q: string): Kind {
  const raw = norm(q).split(/[^\p{L}\p{N}]+/u);
  if (raw.some((w) => LAPTOP_WORDS.has(w))) return 'laptops';
  if (raw.some((w) => PHONE_WORDS.has(w))) return 'phones';
  return searchWords(q).some((w) => LAPTOP_HINTS.has(w) || /^(rtx|gtx)\d*$/.test(w) || /^i[3579]$/.test(w)) ? 'laptops' : 'phones';
}
