/** v3.19.0: the site is for phones AND laptops (Insights, Compare, home page, data monitor). */
import { cleanup, render, screen, fireEvent, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Insights, cpuFamily, gpuOf, ramOf } from '../src/pages/Insights';
import { Compare } from '../src/pages/Compare';
import { mergeDays } from '../src/pages/Home';
import { demoInsights, demoPipeline } from '../src/lib/mockInsights';
import { productProvider } from '../src/lib/api';
import type { MarketDay } from '../src/types/insights';

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

describe('Insights for laptops', () => {
  it('asks the laptops insights and shows the laptop buying guide, not the phone-only cards', async () => {
    const spy = vi.spyOn(productProvider, 'getInsights').mockImplementation(async (kind) => demoInsights(kind));
    const { adaptProducts } = await import('../src/lib/adapter');
    const { demoLaptops } = await import('../src/lib/mockLaptops');
    vi.spyOn(productProvider, 'getOffers').mockResolvedValue(adaptProducts(demoLaptops));
    render(<MemoryRouter initialEntries={['/insights?category=laptops&tab=guide']}><Insights /></MemoryRouter>);
    expect(await screen.findByText('What a graphics card adds')).toBeInTheDocument();
    expect(spy).toHaveBeenCalledWith('laptops');
    for (const t of ['Price by processor', 'Does more memory cost more?', 'Laptops by budget']) expect(screen.getByText(t)).toBeInTheDocument();
    expect(screen.queryByText('Is more storage worth it?')).toBeNull();
    expect(screen.queryByText(/still being prepared/)).toBeNull();     // phone-only sections are not "missing"
  });

  it('switches between phones and laptops', async () => {
    const spy = vi.spyOn(productProvider, 'getInsights').mockImplementation(async (kind) => demoInsights(kind));
    render(<MemoryRouter initialEntries={['/insights']}><Insights /></MemoryRouter>);
    expect(await screen.findByText("How a generation's price changed")).toBeInTheDocument();
    fireEvent.click(within(screen.getByRole('group', { name: 'Products' })).getByRole('button', { name: 'Laptops' }));
    expect(await screen.findByText('Laptops on both stores')).toBeInTheDocument();
    expect(spy).toHaveBeenLastCalledWith('laptops');
    expect(screen.queryByText("How a generation's price changed")).toBeNull();
  });

  it('marks a day with one store missing in the data monitor', async () => {
    const pipe = demoPipeline();
    const last = pipe.pipeline_daily!.map((r) => r.dt).sort().pop()!;
    pipe.pipeline_daily = pipe.pipeline_daily!.filter((r) => !(r.dt === last && r.platform_key === 'noon'));
    vi.spyOn(productProvider, 'getInsights').mockResolvedValue(demoInsights());
    vi.spyOn(productProvider, 'getPipeline').mockResolvedValue(pipe);
    render(<MemoryRouter initialEntries={['/insights?tab=monitor']}><Insights /></MemoryRouter>);
    expect(await screen.findByText(/2 with one store missing/)).toBeInTheDocument();   // the demo already misses Noon one day
    expect(screen.getAllByText('One store missing').length).toBeGreaterThanOrEqual(2);   // the last update and its runs
  });

  it('reads processor, graphics and memory from a laptop name', () => {
    expect(gpuOf('LOQ Core i7-13650HX RTX 4060 16GB RAM')).toBe('RTX 4060');
    expect(gpuOf('MacBook Air 13 M4 16GB RAM')).toBe('Integrated');
    expect(cpuFamily('LOQ Core i7-13650HX RTX 4060 16GB RAM')).toBe('Core i7');
    expect(cpuFamily('Zenbook Core Ultra 7 255H 32GB RAM')).toBe('Core Ultra 7');
    expect(cpuFamily('MacBook Pro 14 M4 Pro 24GB RAM')).toBe('Apple M4 Pro');
    expect(cpuFamily('TUF Ryzen 7 7445HS RTX 4050 16GB RAM')).toBe('Ryzen 7');
    expect(ramOf('Victus Core i5-13420H RTX 3050 8GB RAM')).toBe(8);
  });
});

describe('Compare for laptops', () => {
  it('lists laptops on both stores with links to the laptop pages', async () => {
    const { adaptProducts } = await import('../src/lib/adapter');
    const { demoLaptops } = await import('../src/lib/mockLaptops');
    vi.spyOn(productProvider, 'getOffers').mockResolvedValue(adaptProducts(demoLaptops));
    render(<MemoryRouter initialEntries={['/compare?category=laptops']}><Compare groups={[]} loading={false} /></MemoryRouter>);
    const link = await screen.findByRole('link', { name: /MacBook Air 13 M4/ });
    expect(link.getAttribute('href')).toMatch(/^\/laptop\//);
    expect(screen.getByText('Laptops on both stores, side by side.')).toBeInTheDocument();
  });
});

describe('home page numbers for every product', () => {
  it('adds up phones and laptops per day, the gap weighted by products compared', () => {
    const d = (dt: string, compared: number, gap: number): MarketDay => ({
      dt, amazon_products: 1, noon_products: 1, amazon_listings: 10, noon_listings: 5, compared, noon_cheaper: compared,
      amazon_cheaper: 0, same_price: 0, avg_saving: gap, avg_saving_pct: 1,
    });
    const [m] = mergeDays([d('2026-12-03', 30, 1000)], [d('2026-12-03', 10, 5000)]);
    expect(m.compared).toBe(40);
    expect(m.amazon_listings).toBe(20);
    expect(m.avg_saving).toBe(2000);
  });
});
