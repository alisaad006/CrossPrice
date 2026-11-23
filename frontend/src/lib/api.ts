import { adaptProducts } from './adapter';
import { demoHistory, demoOffers } from './mockData';
import type { AskReply, Offer, PricePoint } from '../types/product';

const base = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '');
const mode = (import.meta.env.VITE_DATA_MODE as string | undefined) ?? 'mock';
export const isApiMode = mode === 'api' && Boolean(base);

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${base}${path}`, { headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json() as Promise<T>;
}

/**
 * Every call the UI makes to the backend. Endpoint paths must match docs/api_contract.md.
 *   GET /offers                       -> latest offer per listing (array or { offers: [...] })
 *   GET /products/{id}/history?days=N -> [{ date, amazon, noon }]
 *   GET /health                       -> { status }
 *   GET /ask?q=...                    -> AskReply (the assistant)
 */
export const productProvider = {
  async getOffers(): Promise<Offer[]> {
    if (!isApiMode) return adaptProducts(demoOffers);
    return adaptProducts(await request<unknown>('/offers'));
  },

  async getHistory(productId: string, days = 30): Promise<PricePoint[]> {
    if (!isApiMode) return demoHistory[productId] ?? [];
    const data = await request<unknown>(`/products/${encodeURIComponent(productId)}/history?days=${days}`);
    return Array.isArray(data) ? (data as PricePoint[]) : [];
  },

  /** The CrossPrice assistant: a question in Arabic or English, answered from today's prices. */
  async ask(question: string, context?: AskReply['context']): Promise<AskReply> {
    if (!isApiMode) {
      return {
        intent: 'other', answer: 'The assistant needs the live API (set VITE_DATA_MODE=api in frontend/.env).', lang: 'en',
        offers: [], rows: [], history: [],
      };
    }
    const params = new URLSearchParams({ q: question });
    if (context?.model) params.set('model', context.model);
    if (context?.storage_gb) params.set('storage_gb', String(context.storage_gb));
    if (context?.condition) params.set('condition', context.condition);
    return request<AskReply>(`/ask?${params.toString()}`);
  },

  async health(): Promise<{ status: string }> {
    if (!isApiMode) return { status: 'ok' };
    return request<{ status: string }>('/health');
  },
};
