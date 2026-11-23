import { describe, expect, it } from 'vitest';
import { productProvider } from '../src/lib/api';

describe('assistant client', () => {
  it('explains that the assistant needs the live API in mock mode', async () => {
    const r = await productProvider.ask('cheapest iphone 15');
    expect(r.offers).toEqual([]);
    expect(r.answer).toMatch(/live API/);
  });
});
