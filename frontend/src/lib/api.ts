import { adaptProducts } from './adapter';
import { demoHistory, demoOffers } from './mockData';
import type { AskReply, Offer, PricePoint } from '../types/product';
import type { Insights, Pipeline } from '../types/insights';
import { category, type Kind } from './kind';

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
 *   GET /offers[?category=laptops]    -> latest offer per listing (array or { offers: [...] })
 *   GET /products/{id}/history?days=N -> [{ date, amazon, noon }]
 *   GET /health                       -> { status }
 *   GET /ask?q=...                    -> AskReply (the assistant)
 *   GET /insights, /insights/pipeline -> Insights, Pipeline (the Insights page)
 */
export const productProvider = {
  async getOffers(kind: Kind = 'phones'): Promise<Offer[]> {
    if (!isApiMode) return kind === 'laptops' ? adaptProducts((await import('./mockLaptops')).demoLaptops) : adaptProducts(demoOffers);
    return adaptProducts(await request<unknown>(kind === 'laptops' ? '/offers?category=laptops' : '/offers'));
  },

  async getHistory(productId: string, days = 30, kind: Kind = 'phones'): Promise<PricePoint[]> {
    if (!isApiMode) return kind === 'laptops' ? [] : demoHistory[productId] ?? [];
    const extra = kind === 'laptops' ? `&category=${category(kind)}` : '';
    const data = await request<unknown>(`/products/${encodeURIComponent(productId)}/history?days=${days}${extra}`);
    return Array.isArray(data) ? (data as PricePoint[]) : [];
  },

  /** The CrossPrice assistant: a question in Arabic or English, answered from today's prices. */
  async ask(question: string, context?: AskReply['context']): Promise<AskReply> {
    if (!isApiMode) {
      // demo mode (no API): say so in the visitor's language, without developer settings
      const ar = /[\u0600-\u06FF]/.test(question);
      return {
        intent: 'other', lang: ar ? 'ar' : 'en', offers: [], rows: [], history: [],
        answer: ar
          ? 'المساعد بيرد من أسعار النهارده، وهي مش متاحة دلوقتي. تقدر تدور على الموبايل أو اللابتوب من خانة البحث وتقارن السعرين على طول.'
          : 'The assistant answers from today\u2019s prices, which are not available right now. You can still search for a phone or a laptop and compare both stores.',
      };
    }
    const params = new URLSearchParams({ q: question });
    if (context?.model) params.set('model', context.model);
    if (context?.storage_gb) params.set('storage_gb', String(context.storage_gb));
    if (context?.condition) params.set('condition', context.condition);
    if (context?.category === 'laptops') params.set('category', 'laptops');
    return request<AskReply>(`/ask?${params.toString()}`);
  },

  /** Market insights from the warehouse. In mock mode: demo numbers built from the mock offers. */
  async getInsights(kind: Kind = 'phones'): Promise<Insights> {
    if (!isApiMode) return (await import('./mockInsights')).demoInsights(kind);
    return request<Insights>(kind === 'laptops' ? '/insights?category=laptops' : '/insights');
  },

  async getPipeline(kind: Kind = 'phones'): Promise<Pipeline> {
    if (!isApiMode) return (await import('./mockInsights')).demoPipeline();
    return request<Pipeline>(kind === 'laptops' ? '/insights/pipeline?category=laptops' : '/insights/pipeline');
  },

  async health(): Promise<{ status: string }> {
    if (!isApiMode) return { status: 'ok' };
    return request<{ status: string }>('/health');
  },
};
