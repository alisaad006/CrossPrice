import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';

afterEach(cleanup);
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Phones } from '../src/pages/Phones';
import { Compare } from '../src/pages/Compare';
import { pageList } from '../src/components/Pagination';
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

const MANY = Array.from({ length: 30 }, (_, i) => group(`p${i + 1}`, i % 2 ? 'Samsung' : 'Apple', 5000 + i * 100));
const renderMany = (url = '/phones') =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes><Route path="/phones" element={<><Phones groups={MANY} loading={false} /><Where /></>} /></Routes>
    </MemoryRouter>,
  );
const cards = () => screen.getAllByRole('link').filter((a) => a.classList.contains('card-link'));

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
    const links = screen.getAllByRole('link').filter((a) => a.classList.contains('card-link'));
    expect(links).toHaveLength(3);
    expect(links[0]).toHaveAttribute('href', '/product/a');
  });
});

describe('Compare page', () => {
  it('counts a phone with the same price on both stores as cheaper at neither', () => {
    const groups = [group('x', 'Apple', 100, 'new', 90), group('y', 'Apple', 100, 'new', 100), group('z', 'Apple', 80, 'new', 95)];
    render(<MemoryRouter><Compare groups={groups} loading={false} /></MemoryRouter>);
    expect(screen.getByText(/\(1 same price\)/)).toBeInTheDocument();
    // every row opens its phone, on phones too (Test2, point 1)
    expect(screen.getAllByRole('link').filter((a) => a.classList.contains('card-link')).map((a) => a.getAttribute('href')))
      .toEqual(expect.arrayContaining(['/product/x', '/product/y', '/product/z']));
    const stat = (label: string) => screen.getByText(label).parentElement!.querySelector('strong')!.textContent;
    expect(stat('cheaper at Amazon.eg')).toBe('1');
    expect(stat('cheaper at Noon')).toBe('1');
  });
});


describe('Test2 report (27 Nov 2026)', () => {
  it('Reset clears the search words too', () => {
    renderPhones('/phones?q=gaaay&sort=name');
    expect(screen.getByText('No phones match “gaaay”')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Clear search and filters' }));
    expect(screen.getByTestId('url').textContent).toBe('?sort=name');
    expect(screen.getByText('3 phones')).toBeInTheDocument();
  });

  it('the breadcrumb Home is a link', () => {
    renderPhones();
    expect(screen.getByRole('link', { name: 'Home' })).toHaveAttribute('href', '/');
  });

  it('says "1 brand", not "1 brands"', () => {
    render(
      <MemoryRouter initialEntries={['/phones']}>
        <Routes><Route path="/phones" element={<Phones groups={[GROUPS[2]]} loading={false} />} /></Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText(/^1 brand, both stores/)).toBeInTheDocument();
  });
});


describe('Phones pages (12 per page)', () => {
  it('draws only 12 phones and the page numbers', () => {
    renderMany();
    expect(cards()).toHaveLength(12);
    expect(screen.getByText('1–12 of 30 phones')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Page 1' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('button', { name: 'Page 3' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
  });

  it('moves to the next page and keeps it in the URL', () => {
    renderMany();
    fireEvent.click(screen.getByRole('button', { name: 'Page 3' }));
    expect(screen.getByTestId('url').textContent).toBe('?page=3');
    expect(cards()).toHaveLength(6);
    expect(cards()[0]).toHaveAttribute('href', '/product/p25');
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
  });

  it('a filter starts again on page 1', () => {
    renderMany('/phones?page=2');
    expect(screen.getByText('13–24 of 30 phones')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /^Samsung/ }));
    expect(screen.getByTestId('url').textContent).toBe('?brand=Samsung');
    expect(screen.getByText('1–12 of 15 phones')).toBeInTheDocument();
  });

  it('a page number past the end shows the last page', () => {
    renderMany('/phones?page=99');
    expect(cards()).toHaveLength(6);
  });

  it('no page numbers when everything fits on one page', () => {
    renderPhones();
    expect(screen.queryByRole('navigation', { name: 'Pages' })).toBeNull();
  });

  it('lists the pages around the current one', () => {
    expect(pageList(1, 5)).toEqual([1, 2, 3, 4, 5]);
    expect(pageList(6, 12)).toEqual([1, '…', 5, 6, 7, '…', 12]);
    expect(pageList(1, 29)).toEqual([1, 2, 3, 4, '…', 29]);
    expect(pageList(29, 29)).toEqual([1, '…', 26, 27, 28, 29]);
  });
});
