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
      expect(r.answer).toMatch(/live API/);
    }
  });
});
