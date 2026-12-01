import type { Condition, Store } from '../types/product';
import { dateLocale, isAr, t } from './i18n';

export const STORES: Store[] = ['amazon', 'noon'];

export const formatPrice = (price: number | null | undefined, currency = 'EGP') => {
  if (price == null) return '—';
  const n = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(price);
  return isAr() && currency === 'EGP' ? `${n} جنيه` : `${currency} ${n}`;
};

export const storeLabel = (s: Store) => (isAr() ? (s === 'amazon' ? 'أمازون' : 'نون') : s === 'amazon' ? 'Amazon.eg' : 'Noon');
export const storeColor = (s: Store) => (s === 'amazon' ? 'var(--store-amazon)' : 'var(--store-noon)');

export const conditionLabel = (c: Condition) =>
  t(c === 'refurbished' ? 'Refurbished' : c === 'used' ? 'Used' : 'New');

export const stockLabel = (s: string) =>
  t(s === 'in_stock' ? 'In stock' : s === 'low_stock' ? 'Only a few left' : s === 'out_of_stock' ? 'Out of stock' : 'Check availability on the store');

/** "2026-11-19T01:10:00+02:00" -> "19 Nov 2026" */
export const formatDate = (iso: string | null | undefined) => {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Africa/Cairo' });
};

/** Axis labels in thousands ("71k", "71.5k") with just enough decimals that nearby ticks never read the same. */
export function kTicks(values: (number | null | undefined)[]) {
  const nums = values.filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  const span = nums.length ? Math.max(...nums) - Math.min(...nums) : 0;
  const digits = span >= 8000 ? 0 : span >= 800 ? 1 : 2;
  return (v: number) => `${Number((v / 1000).toFixed(digits))}${isAr() ? ' ألف' : 'k'}`;
}
