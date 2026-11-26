import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';

afterEach(cleanup);
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Phones } from '../src/pages/Phones';
import { Compare } from '../src/pages/Compare';
import type { Offer, ProductGroup, Store } from '../src/types/product';

const offer = (store: Store, price: number) => ({ store, price, currency: 'EGP' }) as unknown as Offer;
function group(id: string, brand: string, price: number, condition: 'new' | 'refurbished' = 'new', other?: number): ProductGroup {
  const a = offer('amazon', price);
  const n = other != null ? offer('noon', other) : null;
  const cheapest = other != null && other < price ? n : a;
  return {
    id, brand, model: `${brand} ${id}`, storage: '256GB', condition, colors: ['Black'], imageUrl: null,
    offers: n ? [a, n] : [a], byStore: { amazon: a, noon: n } as ProductGroup['byStore'], cheapest,
    onBothStores: !!n, savings: other != null ? Math.abs(price - other) : 0, updatedAt: null,
  };
}
const GROUPS = [group('a', 'Samsung', 8000), group('b', 'Samsung', 25000, 'refurbished'), group('c', 'Apple', 70000)];

function Where() { const l = useLocation(); return <output data-testid="url">{l.search}</output>; }
const renderPhones = (url = '/phones') =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes><Route path="/phones" element={<><Phones groups={GROUPS} loading={false} /><Where /></>} /></Routes>
    </MemoryRouter>,
  );

describe('Phones page', () => {
  it('keeps filters in the URL, so a refresh keeps them', () => {
    renderPhones();
    fireEvent.click(screen.getByRole('button', { name: /^Samsung/ }));
    expect(screen.getByTestId('url').textContent).toBe('?brand=Samsung');
    expect(screen.getByText('2 phones')).toBeInTheDocument();
  });

  it('reads filters back from the URL', () => {
    renderPhones('/phones?brand=Samsung&budget=u10');
    expect(screen.getByText('1 phone')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Under 10K/ })).toHaveAttribute('aria-pressed', 'true');
    expect(document.title).toBe('All phones · CrossPrice');
  });

  it('hides filter options that have no phones today', () => {
    renderPhones();
    expect(screen.queryByRole('button', { name: /^Used/ })).toBeNull();
    expect(screen.getByRole('button', { name: /^Refurbished/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^35K to 60K/ })).toBeNull();
  });

  it('makes the whole card one link', () => {
    renderPhones();
    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(3);
    expect(links[0]).toHaveClass('card-link');
  });
});

describe('Compare page', () => {
  it('counts a phone with the same price on both stores as cheaper at neither', () => {
    const groups = [group('x', 'Apple', 100, 'new', 90), group('y', 'Apple', 100, 'new', 100), group('z', 'Apple', 80, 'new', 95)];
    render(<MemoryRouter><Compare groups={groups} loading={false} /></MemoryRouter>);
    expect(screen.getByText(/3 at the same price|1 at the same price/)).toBeInTheDocument();
    const stat = (label: string) => screen.getByText(label).parentElement!.querySelector('strong')!.textContent;
    expect(stat('cheaper at Amazon.eg')).toBe('1');
    expect(stat('cheaper at Noon')).toBe('1');
  });
});
