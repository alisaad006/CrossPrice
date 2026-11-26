import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Insights } from '../src/pages/Insights';
import { demoInsights, demoPipeline } from '../src/lib/mockInsights';
import { productProvider } from '../src/lib/api';

afterEach(() => vi.restoreAllMocks());

// recharts measures its parent; jsdom has no layout
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

describe('Insights page', () => {
  it('draws every market section from the insights response', async () => {
    vi.spyOn(productProvider, 'getInsights').mockResolvedValue(demoInsights());
    render(<MemoryRouter><Insights /></MemoryRouter>);
    expect(await screen.findByText('Which store is cheaper, day by day')).toBeInTheDocument();
    for (const t of ['Average gap between the stores', 'Biggest price moves this week', "How a generation's price changed",
      'Prices that move the most', 'Stock on each store']) expect(screen.getByText(t)).toBeInTheDocument();
    expect(screen.getAllByText(/iPhone 17 Pro Max · 256GB/).length).toBeGreaterThan(0);   // a top drop
  });

  it('opens the buying guide and the data monitor from the URL', async () => {
    vi.spyOn(productProvider, 'getInsights').mockResolvedValue(demoInsights());
    vi.spyOn(productProvider, 'getPipeline').mockResolvedValue(demoPipeline());
    const { unmount } = render(<MemoryRouter initialEntries={['/insights?tab=guide']}><Insights /></MemoryRouter>);
    expect(await screen.findByText('Is more storage worth it?')).toBeInTheDocument();
    expect(screen.getByText('Does the color change the price?')).toBeInTheDocument();
    unmount();
    render(<MemoryRouter initialEntries={['/insights?tab=monitor']}><Insights /></MemoryRouter>);
    expect(await screen.findByText('Recent price updates')).toBeInTheDocument();
    expect(screen.getAllByText('Done').length).toBeGreaterThan(0);
  });

  it('says which tables are missing instead of failing', async () => {
    vi.spyOn(productProvider, 'getInsights').mockResolvedValue({ ...demoInsights(), stock: null, missing: ['stock'] });
    render(<MemoryRouter><Insights /></MemoryRouter>);
    expect(await screen.findByText(/still being prepared/)).toBeInTheDocument();
  });
});
