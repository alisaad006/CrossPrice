/** GET /api/insights and /api/insights/pipeline (docs/api_contract.md). Built by spark_jobs/gold_insights.py. */
import type { Condition, Store } from './product';

export interface MarketDay {
  dt: string;
  amazon_products: number; noon_products: number;
  amazon_listings: number; noon_listings: number;
  compared: number; amazon_cheaper: number; noon_cheaper: number; same_price: number;
  avg_saving: number | null; avg_saving_pct: number | null;
}

interface ProductCols {
  product_key: string; brand?: string; model: string; storage: string; storage_gb: number; condition: Condition;
}

export interface PriceMove extends ProductCols {
  platform_key: Store; now_dt: string; price_now: number;
  before_dt: string | null; price_before: number | null; change: number | null; change_pct: number | null;
  min_price: number; max_price: number; range_pct: number | null; days_seen: number;
}

export interface GenerationPoint { dt: string; brand?: string; generation: string; condition: Condition; avg_price: number; min_price: number; products: number }

export interface LadderStep {
  product_key: string; brand?: string; model: string; storage: string; storage_gb: number; condition: Condition; price: number;
  prev_gb: number | null; extra_price: number | null; price_per_extra_gb: number | null;
}

export interface ConditionGap {
  brand?: string; model: string; storage_gb: number; new_price: number; refurbished_price: number | null; used_price: number | null;
  refurbished_discount_pct: number | null; used_discount_pct: number | null;
}

export interface PriceBand { platform_key: Store; band: string; band_order: number; products: number }

export interface ColorPremium extends ProductCols {
  color: string; price: number; cheapest_color_price: number; premium: number; premium_pct: number | null; colors: number;
}

export interface Competition extends ProductCols {
  platform_key: Store; listings: number; min_price: number; max_price: number; spread_pct: number | null;
}

export interface StockRow { platform_key: Store; stock_status: string; listings: number }

export interface BrandSummary {
  brand: string; phones: number; amazon_phones: number; noon_phones: number; amazon_listings: number; noon_listings: number;
  min_price: number; avg_price: number; median_price: number; max_price: number;
  on_both: number; amazon_cheaper: number; noon_cheaper: number; avg_gap: number | null;
}

export interface StoreSummary { platform_key: Store; platform_name: string; offers: number; dt: string }

export interface Insights {
  stores: StoreSummary[] | null;
  market_daily: MarketDay[] | null;
  price_moves: PriceMove[] | null;
  generation_index: GenerationPoint[] | null;
  storage_ladder: LadderStep[] | null;
  condition_gap: ConditionGap[] | null;
  price_bands: PriceBand[] | null;
  color_premium: ColorPremium[] | null;
  competition: Competition[] | null;
  stock: StockRow[] | null;
  brand_summary?: BrandSummary[] | null;
  missing: string[];
}

export interface PipelineDay { dt: string; platform_key: Store; rows: number; products: number; loaded_at: string | null }
export interface QualityRow { dt: string; platform_key: Store; reason: string; rows: number }
export interface RunRow {
  run_id: string; run_at: string; category: string; first_day: string | null; last_day: string | null; days: number;
  bronze_rows: number; cleaned_rows: number; valid_rows: number; quarantine_rows: number; quarantine_rate: number;
  status: string;
}

export interface Pipeline {
  pipeline_daily: PipelineDay[] | null;
  quality_daily: QualityRow[] | null;
  runs: RunRow[] | null;
  missing: string[];
}
