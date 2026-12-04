export type Store = 'amazon' | 'noon';
export type Condition = 'new' | 'refurbished' | 'used';

/** One record as the API returns it (same field names as the Silver/Gold tables). */
export interface RawOffer {
  source?: string | null;
  source_product_id?: string | null;
  title?: string | null;
  brand?: string | null;
  model?: string | null;
  storage?: string | null;
  storage_gb?: number | string | null;
  color?: string | null;
  condition?: string | null;
  price?: number | string | null;
  currency?: string | null;
  rating?: number | string | null;
  stock_status?: string | null;
  availability?: string | null;
  url?: string | null;
  image_url?: string | null;
  scraped_at?: string | null;
  dt?: string | null;
  quality_flags?: string[] | null;
  sim_type?: string | null;
  version?: string | null;
  /** Filled by the backend once Gold matching exists; used as the group id when present. */
  product_key?: string | null;
}

/** One listing on one store, cleaned for the UI. */
export interface Offer {
  id: string;
  store: Store;
  title: string;
  brand: string;
  model: string;
  storage: string | null;
  color: string | null;
  condition: Condition;
  price: number | null;
  currency: string;
  rating: number | null;
  stock: 'in_stock' | 'low_stock' | 'out_of_stock' | 'unknown';
  url: string;
  imageUrl: string | null;
  updatedAt: string | null;
  productKey: string;
}

/** The cheapest offer of one product in one store. */
export type StoreOffers = Partial<Record<Store, Offer>>;

/** One phone (model + storage + condition) with its offers from both stores. */
export interface ProductGroup {
  id: string;
  brand: string;
  model: string;
  storage: string | null;
  condition: Condition;
  colors: string[];
  imageUrl: string | null;
  offers: Offer[];
  /** Cheapest offer per store. */
  byStore: StoreOffers;
  /** Cheapest offer overall. */
  cheapest: Offer | null;
  /** True when both Amazon.eg and Noon have a price today. */
  onBothStores: boolean;
  /** Difference between the two stores' lowest prices; 0 unless onBothStores. */
  savings: number;
  updatedAt: string | null;
  /** Set on laptops (useLaptops), so a list that mixes both links each card to the right page. */
  kind?: 'phones' | 'laptops';
}

export interface PricePoint {
  date: string;
  amazon: number | null;
  noon: number | null;
}

/** One phone offer inside an assistant answer (same fields as /api/offers). */
export interface AskOffer {
  product_key: string;
  model: string;
  storage: string | null;
  storage_gb: number | null;
  condition: string | null;
  source: Store;
  store_name: string;
  price: number;
  url: string | null;
  image_url: string | null;
  dt: string | null;
  brand?: string | null;
  category?: 'mobiles' | 'laptops';
}

/** Reply of GET /api/ask. */
export interface AskReply {
  intent: string;
  confidence?: number;
  lang: 'ar' | 'en';
  answer: string;
  offers: AskOffer[];
  rows: unknown[];
  history: PricePoint[];
  suggestions?: string[];
  /** The phone this answer was about; sent back with the next question so follow-ups work. */
  context?: { model: string; exact_model?: boolean; storage_gb: number | null; condition: string | null; category?: 'mobiles' | 'laptops' };
  /** phones or laptops: what the question was about (laptop answers link to /laptop/...) */
  category?: 'mobiles' | 'laptops';
}
