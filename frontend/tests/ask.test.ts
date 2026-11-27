import { afterEach, describe, expect, it, vi } from 'vitest';
import { isApiMode, productProvider } from '../src/lib/api';

afterEach(() => vi.unstubAllGlobals());

describe('assistant client', () => {
  it('asks the API (api mode) or explains it needs it (mock mode)', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ intent: 'cheapest', lang: 'en', answer: 'Cheapest iPhone 15: EGP 48,100 on Noon', offers: [], rows: [], history: [] }),
    });
    vi.stubGlobal('fetch', fetchMock);
    const r = await productProvider.ask('cheapest iphone 15', { model: 'iPhone 15', storage_gb: 128, condition: 'new' });
    if (isApiMode) {
      const url = String(fetchMock.mock.calls[0][0]);
      expect(url).toContain('/ask?q=cheapest+iphone+15');
      expect(url).toContain('model=iPhone+15');
      expect(r.answer).toMatch(/48,100/);
    } else {
      expect(fetchMock).not.toHaveBeenCalled();
      // demo mode talks to the visitor, never about developer settings (Test2 report)
      expect(r.answer).toMatch(/not available right now/);
      expect(r.answer).not.toMatch(/VITE_|\.env/);
      const ar = await productProvider.ask('ايه احسن العروض النهارده');
      expect(ar.lang).toBe('ar');
      expect(ar.answer).toMatch(/مش متاحة/);
    }
  });

  it('demo links open the phone on the store, not the store home page', async () => {
    const { demoOffers } = await import('../src/lib/mockData');
    const urls = demoOffers.map((o) => o.url ?? "");
    expect(urls.every((u) => /amazon\.eg\/s\?k=|noon\.com\/egypt-en\/search\/\?q=/.test(u))).toBe(true);
    expect(urls[0]).toContain('iPhone');
  });
});
