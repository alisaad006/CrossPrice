import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { getLang, setLang, t } from '../src/lib/i18n';
import { AR } from '../src/lib/ar';
import { formatPrice, storeLabel, conditionLabel } from '../src/lib/utils';
import { Compare } from '../src/pages/Compare';
import type { Offer, ProductGroup } from '../src/types/product';

afterEach(() => {
  cleanup();
  setLang('en');
});

const offer = (store: 'amazon' | 'noon', price: number) => ({ store, price, currency: 'EGP' }) as unknown as Offer;
const G: ProductGroup = {
  id: 'x', brand: 'Samsung', model: 'Galaxy A56', storage: '256GB', condition: 'new', colors: [], imageUrl: null,
  offers: [offer('amazon', 20000), offer('noon', 19000)],
  byStore: { amazon: offer('amazon', 20000), noon: offer('noon', 19000) } as ProductGroup['byStore'],
  cheapest: offer('noon', 19000), onBothStores: true, savings: 1000, updatedAt: null,
};

describe('language switch', () => {
  it('starts in English and keeps English text', () => {
    expect(getLang()).toBe('en');
    expect(t('Find a phone')).toBe('Find a phone');
    expect(document.documentElement.dir).not.toBe('rtl');
  });

  it('Arabic turns the page right to left and is remembered', () => {
    setLang('ar');
    expect(document.documentElement.dir).toBe('rtl');
    expect(document.documentElement.lang).toBe('ar');
    expect(localStorage.getItem('crossprice-lang')).toBe('ar');
    expect(t('Find a phone')).toBe('دوّر على موبايل');
  });

  it('fills placeholders and falls back to English for unknown text', () => {
    setLang('ar');
    expect(t('Save {price}', { price: '1,000 جنيه' })).toBe('وفّر 1,000 جنيه');
    expect(t('A sentence with no translation')).toBe('A sentence with no translation');
  });

  it('prices, stores and conditions follow the language', () => {
    expect(formatPrice(12500)).toBe('EGP 12,500');
    setLang('ar');
    expect(formatPrice(12500)).toBe('12,500 جنيه');
    expect(storeLabel('amazon')).toBe('أمازون');
    expect(conditionLabel('refurbished')).toBe('متجدد');
  });

  it('every placeholder in an English key is kept in its Arabic text', () => {
    for (const [en, ar] of Object.entries(AR)) {
      for (const v of en.match(/\{\w+\}/g) ?? []) expect(ar, en).toContain(v);
    }
  });

  it('renders a page in Arabic', () => {
    setLang('ar');
    render(<MemoryRouter><Compare groups={[G]} loading={false} /></MemoryRouter>);
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('قارن بذكاء');
    expect(screen.getByText('أرخص في نون')).toBeTruthy();
  });
});

describe('laptops', () => {
  it('the catalog in laptop mode links to /laptop/ and says laptops', async () => {
    const { Phones } = await import('../src/pages/Phones');
    render(<MemoryRouter><Phones kind="laptops" groups={[G]} loading={false} /></MemoryRouter>);
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('All laptops');
    const link = screen.getByRole('link', { name: /Galaxy A56/ });
    expect(link.getAttribute('href')).toBe('/laptop/x');
    expect(screen.getByRole('searchbox').getAttribute('placeholder')).toContain('MacBook');
  });

  it('asks the API for laptops with ?category=laptops', async () => {
    const { itemPath, listPath, category } = await import('../src/lib/kind');
    expect(category('laptops')).toBe('laptops');
    expect(category('phones')).toBe('mobiles');
    expect(listPath('laptops')).toBe('/laptops');
    expect(itemPath('phones', 'ab')).toBe('/product/ab');
  });
});
