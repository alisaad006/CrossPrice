import { usePageTitle } from '../lib/usePageTitle';
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts';
import { PulseIcon, ArrowDownRightIcon, ArrowUpRightIcon, DatabaseIcon, InfoIcon, ChartLineIcon as LineIcon, ShoppingBagIcon } from '@phosphor-icons/react';
import { isApiMode, productProvider } from '../lib/api';
import { conditionLabel, formatPrice, storeLabel } from '../lib/utils';
import { latestDataRun, runStatus } from '../lib/runs';
import type { Condition, Store } from '../types/product';
import type { Insights as InsightsData, Pipeline, PriceMove } from '../types/insights';
import { dateLocale, t } from '../lib/i18n';
import { itemPath, listPath, type Kind } from '../lib/kind';
import { useLaptops } from '../lib/useLaptops';
import type { ProductGroup } from '../types/product';

/** Phones or laptops (?category=laptops): every card reads it to link and word itself right. */
const KindCtx = createContext<Kind>('phones');
const useKind = () => useContext(KindCtx);
/** The phone sentence or the laptop sentence. */
const per = (kind: Kind, phones: string, laptops: string) => (kind === 'laptops' ? laptops : phones);
/** Sections the warehouse builds for phones only (generations, storage ladder, phone price bands, colours). */
const PHONE_ONLY = ['generation_index', 'storage_ladder', 'price_bands', 'color_premium'];

/* Chart colors are CSS variables (styles.css, .app / .app.dark), so light and dark each get their own validated steps. */
const C = {
  amazon: 'var(--viz-amazon)', noon: 'var(--viz-noon)', new: 'var(--viz-new)', refurbished: 'var(--viz-refurb)',
  used: 'var(--viz-used)', same: 'var(--viz-same)', accent: 'var(--viz-accent)', grid: 'var(--viz-grid)', axis: 'var(--viz-axis)',
};
const STORE_COLOR: Record<Store, string> = { amazon: C.amazon, noon: C.noon };
const STOCK = [
  { key: 'in_stock', label: 'In stock' as string, color: 'var(--status-good)' },
  { key: 'low_stock', label: 'Few left', color: 'var(--status-warning)' },
  { key: 'out_of_stock', label: 'Out of stock', color: 'var(--status-critical)' },
  { key: 'unknown', label: 'Not stated', color: 'var(--viz-same)' },
];

const TABS = [
  { id: 'market', label: 'Market', icon: LineIcon },
  { id: 'guide', label: 'Buying guide', icon: ShoppingBagIcon },
  { id: 'monitor', label: 'Data quality', icon: DatabaseIcon },
] as const;
type Tab = (typeof TABS)[number]['id'];

/* ------------------------------------------------------------------ helpers */
const k = (v: number) => (Math.abs(v) >= 1000 ? `${Math.round(v / 1000)}${t('k')}` : `${Math.round(v)}`);
const egp = (v: number | null | undefined) => formatPrice(v);
const pct = (v: number | null | undefined, sign = false) =>
  v == null ? '—' : `${sign && v > 0 ? '+' : ''}${v.toFixed(1).replace(/\.0$/, '')}%`;
export const day = (iso: string) => {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString(dateLocale(), { day: 'numeric', month: 'short', timeZone: 'UTC' });
};
const phone = (r: { model: string; storage?: string | null; storage_gb?: number; condition?: Condition }) =>
  [r.model, r.storage ?? (r.storage_gb ? `${r.storage_gb}GB` : null), r.condition && r.condition !== 'new' ? conditionLabel(r.condition) : null]
    .filter(Boolean).join(' · ');
/** Y range for a price line: at least ±5% around the data, on whole thousands, so small moves are not blown up. */
const niceDomain = ([lo, hi]: readonly [number, number]): [number, number] => {
  const mid = (lo + hi) / 2;
  const half = Math.max((hi - lo) / 2 * 1.2, mid * 0.05);
  return [Math.max(0, Math.floor((mid - half) / 1000) * 1000), Math.ceil((mid + half) / 1000) * 1000];
};
const gb = (n: number) => (n >= 1024 ? `${n / 1024}TB` : `${n}GB`);
const genNumber = (g: string) => {
  const m = g.match(/\d+/);
  return m ? Number(m[0]) : g.includes('Air') ? 17.5 : 99;   // named models without a number go last
};
/** Options grouped by brand (<optgroup>), newest number first inside each brand. */
function GroupedOptions({ items }: { items: { brand?: string; name: string }[] }) {
  const byBrand = new Map<string, string[]>();
  for (const it of items) {
    const b = it.brand ?? t('Other');
    if (!byBrand.has(b)) byBrand.set(b, []);
    if (!byBrand.get(b)!.includes(it.name)) byBrand.get(b)!.push(it.name);
  }
  const order = (g: string) => (genNumber(g) === 99 ? -1 : genNumber(g));
  if (byBrand.size === 1) return <>{[...byBrand.values()][0].sort((a, b) => order(b) - order(a) || a.localeCompare(b)).map((n) => <option key={n}>{n}</option>)}</>;
  return (
    <>
      {[...byBrand.entries()].map(([b, names]) => (
        <optgroup key={b} label={b}>
          {names.sort((x, y) => order(y) - order(x) || x.localeCompare(y)).map((n) => <option key={n}>{n}</option>)}
        </optgroup>
      ))}
    </>
  );
}

const axisProps = { tick: { fontSize: 12, fill: C.axis }, axisLine: false, tickLine: false } as const;
const tooltipProps = {
  contentStyle: {
    background: 'var(--tooltip-bg)', border: '1px solid var(--line)', borderRadius: 12, fontSize: 12,
    color: 'var(--ink)', boxShadow: 'var(--shadow)',
  },
  labelStyle: { color: 'var(--ink)', fontWeight: 700, marginBottom: 4 },
  itemStyle: { color: 'var(--ink)', padding: 0 },
  cursor: { fill: 'var(--soft)', stroke: 'var(--line)' },
} as const;

function Card({ title, sub, children, wide, id }: { title: string; sub?: ReactNode; children: ReactNode; wide?: boolean; id?: string }) {
  return (
    <section className={wide ? 'viz-card wide' : 'viz-card'} aria-labelledby={id}>
      <header>
        <h2 id={id}>{title}</h2>
        {sub && <p>{sub}</p>}
      </header>
      {children}
    </section>
  );
}

function Empty({ children }: { children?: ReactNode }) {
  return <p className="viz-empty">{children ?? t('Not enough data yet. This fills in as more days are collected.')}</p>;
}

function Kpi({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="kpi">
      <small>{label}</small>
      <strong>{value}</strong>
      {note && <span>{note}</span>}
    </div>
  );
}

function StoreTag({ store }: { store: Store }) {
  return <span className="store-tag"><i style={{ background: STORE_COLOR[store] }} />{storeLabel(store)}</span>;
}

/** Items ordered by the brand's number of phones (brand_summary), keeping each item once. */
function brandOrdered<T extends { brand?: string; name: string }>(data: InsightsData, items: T[]): T[] {
  const rank = new Map((data.brand_summary ?? []).map((b, i) => [b.brand, i]));
  const seen = new Set<string>();
  const newest = (g: string) => (genNumber(g) === 99 ? -1 : genNumber(g));
  // biggest brand first, newest generation first inside a brand: the first item is the default choice
  return items.filter((i) => (seen.has(i.name) ? false : (seen.add(i.name), true)))
    .sort((a, b) => (rank.get(a.brand ?? '') ?? 99) - (rank.get(b.brand ?? '') ?? 99)
      || newest(b.name) - newest(a.name) || a.name.localeCompare(b.name));
}

function BrandsCard({ data }: { data: InsightsData }) {
  const kind = useKind();
  const rows = data.brand_summary ?? [];
  if (rows.length < 2) return null;
  const chart = rows.map((b) => ({ brand: b.brand, amazon: b.amazon_phones, noon: b.noon_phones }));
  return (
    <Card id="brands" wide title={t('Brands at a glance')} sub={t(per(kind, 'Phones each store sells per brand today, the price range, and which store wins on the phones both sell', 'Laptops each store sells per brand today, the price range, and which store wins on the laptops both sell'))}>
      <div className="brands-viz">
        <ResponsiveContainer width="100%" height={Math.max(220, rows.length * 34 + 40)}>
          <BarChart data={chart} layout="vertical" margin={{ top: 4, right: 30, left: 4, bottom: 0 }} barGap={2} barCategoryGap="24%">
            <CartesianGrid horizontal={false} stroke={C.grid} />
            <XAxis type="number" allowDecimals={false} {...axisProps} />
            <YAxis type="category" dataKey="brand" width={70} {...axisProps} />
            <Tooltip {...tooltipProps} formatter={(v, n) => [t(per(kind, '{n} phones', '{n} laptops'), { n: String(v) }), n]} />
            <Legend verticalAlign="top" align="left" height={28} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="amazon" name={t('Amazon.eg')} fill={C.amazon} radius={[0, 4, 4, 0]} maxBarSize={12} />
            <Bar dataKey="noon" name={t('Noon')} fill={C.noon} radius={[0, 4, 4, 0]} maxBarSize={12} />
          </BarChart>
        </ResponsiveContainer>
        <div className="table-wrap">
          <table className="viz-table brand-table">
            <thead><tr><th>{t('Brand')}</th><th>{t(per(kind, 'Phones', 'Laptops'))}</th><th>{t('From')}</th><th className="hide-sm">{t('Typical')}</th><th>{t('Cheaper on')}</th></tr></thead>
            <tbody>
              {rows.map((b) => {
                const winner = b.on_both === 0 ? null : b.noon_cheaper > b.amazon_cheaper ? 'noon' : b.amazon_cheaper > b.noon_cheaper ? 'amazon' : 'even';
                return (
                  <tr key={b.brand}>
                    <td><Link to={`${listPath(kind)}?brand=${encodeURIComponent(b.brand)}`}><b>{b.brand}</b></Link></td>
                    <td>{b.phones}</td>
                    <td>{egp(b.min_price)}</td>
                    <td className="hide-sm">{egp(b.median_price)}</td>
                    <td>{winner == null ? <small>{t('not on both')}</small> : winner === 'even'
                      ? <small>{t('even')} ({b.on_both})</small>
                      : <span className="cheaper-on"><StoreTag store={winner} /> <small>{winner === 'noon' ? b.noon_cheaper : b.amazon_cheaper}/{b.on_both}</small></span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </Card>
  );
}

/* ------------------------------------------------------------------ Market tab */
function Market({ data, brandPicked }: { data: InsightsData; brandPicked: boolean }) {
  const kind = useKind();
  const days = data.market_daily ?? [];
  const today = days[days.length - 1];
  const duel = days.filter((d) => d.compared > 0).map((d) => ({ ...d, label: day(d.dt) }));
  const moves = (data.price_moves ?? []).filter((m) => m.change != null && m.change !== 0);
  const drops = [...moves].sort((a, b) => (a.change_pct ?? 0) - (b.change_pct ?? 0)).filter((m) => (m.change ?? 0) < 0).slice(0, 6);
  const rises = [...moves].sort((a, b) => (b.change_pct ?? 0) - (a.change_pct ?? 0)).filter((m) => (m.change ?? 0) > 0).slice(0, 6);
  const volatile = (data.price_moves ?? []).filter((m) => m.days_seen >= 3 && m.range_pct != null)
    .sort((a, b) => (b.range_pct ?? 0) - (a.range_pct ?? 0)).slice(0, 6);

  const genItems = useMemo(() => brandOrdered(data, (data.generation_index ?? []).map((g) => ({ brand: g.brand, name: g.generation }))),
    [data]);
  const gens = genItems.map((g) => g.name);
  const [gen, setGen] = useState('');
  const chosen = gen || gens[0] || '';
  const genSeries = useMemo(() => {
    const byDay = new Map<string, { label: string; new?: number; refurbished?: number; used?: number }>();
    for (const g of data.generation_index ?? []) {
      if (g.generation !== chosen) continue;
      const row = byDay.get(g.dt) ?? { label: day(g.dt) };
      row[g.condition] = g.avg_price;
      byDay.set(g.dt, row);
    }
    return [...byDay.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, v]) => v);
  }, [data.generation_index, chosen]);
  const hasUsed = genSeries.some((r) => r.used != null);
  /** One sentence above the chart: where the new price is now and how far it moved since the first day. */
  const genSummary = (() => {
    const pts = genSeries.filter((r) => r.new != null);
    if (pts.length < 2) return null;
    // compare with up to 7 collected days back, so one odd early day does not decide the headline
    const first = pts[Math.max(0, pts.length - 7)], last = pts[pts.length - 1];
    const change = ((last.new! - first.new!) / first.new!) * 100;
    return { now: last.new!, since: first.label, change };
  })();
  const hasRefurb = genSeries.some((r) => r.refurbished != null);

  const stock = (['amazon', 'noon'] as Store[]).map((store) => {
    const rows = (data.stock ?? []).filter((s) => s.platform_key === store);
    const total = rows.reduce((n, r) => n + r.listings, 0);
    return { store, total, parts: STOCK.map((s) => ({ ...s, n: rows.find((r) => r.stock_status === s.key)?.listings ?? 0 })) };
  }).filter((s) => s.total > 0);

  const offers = (s: Store) => data.stores?.find((x) => x.platform_key === s)?.offers;

  return (
    <>
      <div className="kpi-row">
        <Kpi label={t('Offers today')} value={(offers('amazon') ?? 0) + (offers('noon') ?? 0)}
          note={<><StoreTag store="amazon" /> {offers('amazon') ?? 0} · <StoreTag store="noon" /> {offers('noon') ?? 0}</>} />
        <Kpi label={t(per(kind, 'Phones on both stores', 'Laptops on both stores'))} value={today?.compared ?? '—'} note={today ? t('on {day}', { day: day(today.dt) }) : undefined} />
        <Kpi
          label={t('Cheaper store today')}
          value={today && today.compared ? (today.noon_cheaper > today.amazon_cheaper ? storeLabel('noon') : today.amazon_cheaper > today.noon_cheaper ? storeLabel('amazon') : t('Even')) : '—'}
          note={today && today.compared ? `${storeLabel('noon')} ${today.noon_cheaper} · ${storeLabel('amazon')} ${today.amazon_cheaper} · ${t('same')} ${today.same_price}` : undefined}
        />
        <Kpi label={t('Average gap')} value={egp(today?.avg_saving)} note={today?.avg_saving_pct != null ? t('{pct} of the price', { pct: pct(today.avg_saving_pct) }) : undefined} />
      </div>

      <div className="viz-grid">
        {!brandPicked && <BrandsCard data={data} />}
        <Card id="duel" title={t('Which store is cheaper, day by day')} sub={t(per(kind, 'Phones sold by both stores, counted by the store with the lower price', 'Laptops sold by both stores, counted by the store with the lower price'))}>
          {duel.length ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={duel} margin={{ top: 8, right: 8, left: -14, bottom: 0 }} barCategoryGap="28%">
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="label" {...axisProps} />
                <YAxis allowDecimals={false} {...axisProps} />
                <Tooltip {...tooltipProps} />
                <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="noon_cheaper" name={t('Noon cheaper')} stackId="d" fill={C.noon} stroke="var(--viz-surface)" strokeWidth={1} />
                <Bar dataKey="amazon_cheaper" name={t('Amazon.eg cheaper')} stackId="d" fill={C.amazon} stroke="var(--viz-surface)" strokeWidth={1} />
                <Bar dataKey="same_price" name={t('Same price')} stackId="d" fill={C.same} stroke="var(--viz-surface)" strokeWidth={1} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <Empty />}
        </Card>

        <Card id="gap" title={t('Average gap between the stores')} sub={t('How much you save, on average, by picking the cheaper store')}>
          {duel.length ? (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={duel} margin={{ top: 16, right: 16, left: -6, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="label" {...axisProps} />
                <YAxis tickFormatter={k} {...axisProps} width={44} />
                <Tooltip {...tooltipProps} formatter={(v, _n, p) => [`${egp(Number(v))} (${pct((p?.payload as { avg_saving_pct?: number })?.avg_saving_pct)})`, t('Average gap')]} />
                <Line dataKey="avg_saving" name={t('Average gap')} stroke={C.accent} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: 'var(--viz-surface)' }} activeDot={{ r: 6 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : <Empty />}
        </Card>

        <Card id="moves" wide title={t('Biggest price moves this week')} sub={t('Lowest price on each store today vs. about a week ago')}>
          {drops.length || rises.length ? (
            <div className="moves">
              <MoveList title={t('Dropped')} icon={<ArrowDownRightIcon size={16} />} rows={drops} kind="down" />
              <MoveList title={t('Went up')} icon={<ArrowUpRightIcon size={16} />} rows={rises} kind="up" />
            </div>
          ) : <Empty>{t('No price changes in the last week yet.')}</Empty>}
        </Card>

        {(data.generation_index?.length ?? 0) > 0 && <Card id="gen" wide title={t('How a generation\'s price changed')}
          sub={<>{t('Average price of all {name} models, day by day', { name: chosen || t('model') })}{' '}
            {gens.length > 1 && (
              <select aria-label={t('Generation')} value={chosen} onChange={(e) => setGen(e.target.value)} className="viz-select">
                <GroupedOptions items={genItems} />
              </select>
            )}</>}>
          {genSummary && (
            <p className="gen-summary">
              {t('A new {name} costs', { name: chosen })} <strong>{egp(genSummary.now)}</strong> {t('on average today,')}{' '}
              {Math.abs(genSummary.change) < 0.5
                ? <>{t('about the same as on {day}.', { day: genSummary.since })}</>
                : <><strong className={genSummary.change < 0 ? 'down' : 'up'}>{t(genSummary.change < 0 ? 'down' : 'up')} {Math.abs(genSummary.change).toFixed(1)}%</strong> {t('since {day}.', { day: genSummary.since })}</>}
            </p>
          )}
          {genSeries.length > 1 ? (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={genSeries} margin={{ top: 8, right: 16, left: -6, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="label" {...axisProps} />
                <YAxis tickFormatter={k} domain={niceDomain} {...axisProps} width={44} />
                <Tooltip {...tooltipProps} formatter={(v) => egp(Number(v))} />
                {(hasRefurb || hasUsed) && <Legend verticalAlign="top" align="left" height={30} iconType="plainline" wrapperStyle={{ fontSize: 12 }} />}
                <Line dataKey="new" name={t('New')} stroke={C.new} strokeWidth={2} dot={{ r: 3, strokeWidth: 0, fill: C.new }} activeDot={{ r: 5 }} connectNulls />
                {hasRefurb && <Line dataKey="refurbished" name={t('Refurbished')} stroke={C.refurbished} strokeWidth={2} strokeDasharray="6 4" dot={false} connectNulls />}
                {hasUsed && <Line dataKey="used" name={t('Used')} stroke={C.used} strokeWidth={2} strokeDasharray="2 4" dot={false} connectNulls />}
              </LineChart>
            </ResponsiveContainer>
          ) : <Empty />}
        </Card>}

        <Card id="volatile" title={t('Prices that move the most')} sub={t('Gap between the highest and lowest price in the last 30 days')}>
          {volatile.length ? (
            <ul className="range-list">
              {volatile.map((m) => (
                <li key={`${m.product_key}-${m.platform_key}`}>
                  <div>
                    <Link to={itemPath(kind, m.product_key)}>{phone(m)}</Link>
                    <small><StoreTag store={m.platform_key} /> {t('{a} to {b}', { a: egp(m.min_price), b: egp(m.max_price) })}</small>
                  </div>
                  <span className="range-bar" aria-hidden="true"><i style={{ width: `${Math.min(100, (m.range_pct ?? 0) * 4)}%` }} /></span>
                  <b>{pct(m.range_pct)}</b>
                </li>
              ))}
            </ul>
          ) : <Empty />}
        </Card>

        <Card id="stock" title={t('Stock on each store')} sub={t('Listings today by availability')}>
          {stock.length ? (
            <div className="stock-bars">
              {stock.map((s) => (
                <div key={s.store} className="stock-row">
                  <StoreTag store={s.store} />
                  <div className="stack" role="img" aria-label={s.parts.filter((p) => p.n).map((p) => `${t(p.label)} ${p.n}`).join('، ')}>
                    {s.parts.filter((p) => p.n).map((p) => (
                      <span key={p.key} style={{ flexGrow: p.n, background: p.color }} title={`${t(p.label)}: ${p.n}`} />
                    ))}
                  </div>
                  <small>{s.parts.filter((p) => p.n).map((p) => `${t(p.label)} ${p.n}`).join(' · ')}</small>
                </div>
              ))}
              <div className="viz-legend">{STOCK.map((s) => <span key={s.key}><i style={{ background: s.color }} />{t(s.label)}</span>)}</div>
            </div>
          ) : <Empty />}
        </Card>
      </div>
    </>
  );
}

function MoveList({ title, icon, rows, kind: dir }: { title: string; icon: ReactNode; rows: PriceMove[]; kind: 'up' | 'down' }) {
  const kind = useKind();
  return (
    <div className="move-list">
      <h3 className={dir}>{icon}{title}</h3>
      {rows.length ? (
        <ul>
          {rows.map((m) => (
            <li key={`${m.product_key}-${m.platform_key}`}>
              <div>
                <Link to={itemPath(kind, m.product_key)}>{phone(m)}</Link>
                <small><StoreTag store={m.platform_key} /> {egp(m.price_before)} → {egp(m.price_now)}</small>
              </div>
              <span className={`chip ${dir}`}>{pct(m.change_pct, true)}</span>
            </li>
          ))}
        </ul>
      ) : <Empty>{t('Nothing this week.')}</Empty>}
    </div>
  );
}

/* ------------------------------------------------------------------ Buying guide tab */
function Guide({ data }: { data: InsightsData }) {
  const kind = useKind();
  const ladderItems = useMemo(() => {
    const counts = new Map<string, number>();
    for (const s of data.storage_ladder ?? []) if (s.condition === 'new') counts.set(s.model, (counts.get(s.model) ?? 0) + 1);
    const rows = (data.storage_ladder ?? []).filter((s) => (counts.get(s.model) ?? 0) > 1).map((s) => ({ brand: s.brand, name: s.model }));
    return brandOrdered(data, rows);
  }, [data]);
  const ladderModels = ladderItems.map((m) => m.name);
  const [model, setModel] = useState('');
  const ladderModel = model || ladderModels[0] || '';
  const ladder = (data.storage_ladder ?? []).filter((s) => s.model === ladderModel && s.condition === 'new')
    .map((s) => ({ ...s, label: gb(s.storage_gb) }));

  const gaps = (data.condition_gap ?? []).filter((g) => g.refurbished_discount_pct != null || g.used_discount_pct != null)
    .map((g) => ({ ...g, label: `${g.model} ${gb(g.storage_gb)}` }))
    .sort((a, b) => (b.refurbished_discount_pct ?? b.used_discount_pct ?? 0) - (a.refurbished_discount_pct ?? a.used_discount_pct ?? 0))
    .slice(0, 10);
  const gapsHaveUsed = gaps.some((g) => g.used_discount_pct != null);
  const gapsHaveRefurb = gaps.some((g) => g.refurbished_discount_pct != null);

  const latestDt = (data.generation_index ?? []).reduce((m, g) => (g.dt > m ? g.dt : m), '');
  const genValue = useMemo(() => {
    const rows = new Map<string, { generation: string; new?: number; refurbished?: number; used?: number }>();
    for (const g of data.generation_index ?? []) {
      if (g.dt !== latestDt) continue;
      const row = rows.get(g.generation) ?? { generation: g.generation };
      row[g.condition] = g.min_price;
      rows.set(g.generation, row);
    }
    return [...rows.values()].sort((a, b) => genNumber(a.generation) - genNumber(b.generation)).slice(-14);
  }, [data.generation_index, latestDt]);

  const bands = useMemo(() => {
    const rows = new Map<number, { band: string; amazon: number; noon: number }>();
    for (const b of data.price_bands ?? []) {
      const row = rows.get(b.band_order) ?? { band: b.band, amazon: 0, noon: 0 };
      row[b.platform_key] = b.products;
      rows.set(b.band_order, row);
    }
    return [...rows.entries()].sort(([a], [b]) => a - b).map(([, v]) => v);
  }, [data.price_bands]);

  const colors = (data.color_premium ?? []).filter((c) => c.premium > 0)
    .sort((a, b) => (b.premium_pct ?? 0) - (a.premium_pct ?? 0)).slice(0, 8);

  const comp = data.competition ?? [];
  const scatter = (s: Store) => comp.filter((c) => c.platform_key === s && c.spread_pct != null)
    .map((c) => ({ x: c.listings, y: c.spread_pct, name: phone(c) }));
  const crowded = [...comp].sort((a, b) => b.listings - a.listings).slice(0, 5);

  return (
    <div className="viz-grid">
      {kind === 'laptops' && <LaptopGuide />}
      {kind === 'phones' && <Card id="ladder" title={t('Is more storage worth it?')}
        sub={<>{t('Lowest new price for each storage size')}{' '}
          {ladderModels.length > 1 && (
            <select aria-label={t('Phone')} value={ladderModel} onChange={(e) => setModel(e.target.value)} className="viz-select">
              <GroupedOptions items={ladderItems} />
            </select>
          )}</>}>
        {ladder.length > 1 ? (
          <>
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={ladder} margin={{ top: 22, right: 8, left: -6, bottom: 0 }} barCategoryGap="30%">
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="label" {...axisProps} />
                <YAxis tickFormatter={k} {...axisProps} width={44} />
                <Tooltip {...tooltipProps} formatter={(v) => [egp(Number(v)), t('Lowest price')]} />
                <Bar dataKey="price" fill={C.accent} radius={[4, 4, 0, 0]} maxBarSize={56}>
                  <LabelList dataKey="price" position="top" formatter={(v) => k(Number(v))} style={{ fontSize: 12, fill: 'var(--sub)', fontWeight: 700 }} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <ul className="steps-list">
              {ladder.filter((s) => s.extra_price != null).map((s) => (
                <li key={s.storage_gb}>
                  <span>{t('{a} to {b}', { a: gb(s.prev_gb ?? 0), b: s.label })}</span>
                  <b className={(s.extra_price ?? 0) < 0 ? 'down' : ''}>{(s.extra_price ?? 0) >= 0 ? '+' : ''}{egp(s.extra_price)}</b>
                  <small>{s.price_per_extra_gb != null ? t('{price} per extra GB', { price: egp(s.price_per_extra_gb) }) : ''}</small>
                </li>
              ))}
            </ul>
          </>
        ) : <Empty>{t('No phone has more than one storage size in today’s prices.')}</Empty>}
      </Card>}

      <Card id="refurb" title={t('New vs refurbished')} sub={t(per(kind, 'How much less a refurbished or used phone costs than the same one new', 'How much less a refurbished or used laptop costs than the same one new'))}>
        {gaps.length ? (
          <ResponsiveContainer width="100%" height={Math.max(180, gaps.length * 34 + 50)}>
            <BarChart data={gaps} layout="vertical" margin={{ top: 4, right: 40, left: 8, bottom: 0 }} barGap={2} barCategoryGap="22%">
              <CartesianGrid horizontal={false} stroke={C.grid} />
              <XAxis type="number" tickFormatter={(v) => `${v}%`} {...axisProps} />
              <YAxis type="category" dataKey="label" width={150} {...axisProps} />
              <Tooltip {...tooltipProps} formatter={(v, n) => [`${pct(Number(v))} cheaper`, n]} />
              {(gapsHaveUsed && gapsHaveRefurb) && <Legend verticalAlign="top" align="left" height={28} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />}
              {gapsHaveRefurb && (
                <Bar dataKey="refurbished_discount_pct" name={t('Refurbished')} fill={C.refurbished} radius={[0, 4, 4, 0]} maxBarSize={14}>
                  <LabelList dataKey="refurbished_discount_pct" position="right" formatter={(v) => (v == null ? '' : `${Math.round(Number(v))}%`)} style={{ fontSize: 12, fill: 'var(--sub)' }} />
                </Bar>
              )}
              {gapsHaveUsed && (
                <Bar dataKey="used_discount_pct" name={t('Used')} fill={C.used} radius={[0, 4, 4, 0]} maxBarSize={14}>
                  <LabelList dataKey="used_discount_pct" position="right" formatter={(v) => (v == null ? '' : `${Math.round(Number(v))}%`)} style={{ fontSize: 12, fill: 'var(--sub)' }} />
                </Bar>
              )}
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty>{t(per(kind, 'No phone is sold both new and refurbished today.', 'No laptop is sold both new and refurbished today.'))}</Empty>}
      </Card>

      {kind === 'phones' && <>
      <Card id="generations" title={t('What each generation costs today')} sub={t('The cheapest way into each generation today: lowest price of any model and storage (pick a brand above to see all of its generations)')}>
        {genValue.length ? (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={genValue} margin={{ top: 8, right: 8, left: -6, bottom: 0 }} barGap={2} barCategoryGap="24%">
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="generation" {...axisProps} interval={0} angle={genValue.length > 7 ? -30 : 0} textAnchor={genValue.length > 7 ? 'end' : 'middle'}
                height={genValue.length > 7 ? 56 : 30} tickFormatter={(g: string) => g.replace(/^(iPhone|Galaxy|Huawei|Oppo|Honor|Vivo|Realme|Infinix) /, '')} />
              <YAxis tickFormatter={k} {...axisProps} width={44} />
              <Tooltip {...tooltipProps} formatter={(v, n) => [egp(Number(v)), n]} labelFormatter={(g) => String(g)} />
              <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="new" name={t('New')} fill={C.new} radius={[4, 4, 0, 0]} maxBarSize={26} />
              {genValue.some((g) => g.refurbished != null) && <Bar dataKey="refurbished" name={t('Refurbished')} fill={C.refurbished} radius={[4, 4, 0, 0]} maxBarSize={26} />}
              {genValue.some((g) => g.used != null) && <Bar dataKey="used" name={t('Used')} fill={C.used} radius={[4, 4, 0, 0]} maxBarSize={26} />}
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </Card>

      <Card id="bands" title={t('Phones by budget')} sub={t('How many phones each store has in each price range (lowest price per phone)')}>
        {bands.length ? (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={bands} margin={{ top: 8, right: 8, left: -14, bottom: 0 }} barGap={2} barCategoryGap="26%">
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="band" {...axisProps} />
              <YAxis allowDecimals={false} {...axisProps} />
              <Tooltip {...tooltipProps} labelFormatter={(b) => `EGP ${String(b).replace('-', ' to ')}`} />
              <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="amazon" name={t('Amazon.eg')} fill={C.amazon} radius={[4, 4, 0, 0]} maxBarSize={34}>
                <LabelList dataKey="amazon" position="top" style={{ fontSize: 12, fill: 'var(--sub)' }} />
              </Bar>
              <Bar dataKey="noon" name={t('Noon')} fill={C.noon} radius={[4, 4, 0, 0]} maxBarSize={34}>
                <LabelList dataKey="noon" position="top" style={{ fontSize: 12, fill: 'var(--sub)' }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </Card>

      <Card id="colors" wide title={t('Does the color change the price?')} sub={t('Colors that cost more than the cheapest color of the same phone')}>
        {colors.length ? (
          <ul className="color-list-viz">
            {colors.map((c) => (
              <li key={`${c.product_key}-${c.color}`}>
                <div>
                  <Link to={itemPath(kind, c.product_key)}>{phone(c)}</Link>
                  <small>{c.color} vs. cheapest color at {egp(c.cheapest_color_price)}</small>
                </div>
                <b>+{egp(c.premium)}</b>
                <span className="chip up">{pct(c.premium_pct, true)}</span>
              </li>
            ))}
          </ul>
        ) : <Empty>{t('Every color of the same phone costs the same today.')}</Empty>}
      </Card>
      </>}

      <Card id="sellers" wide title={t('More sellers, bigger price gaps?')}
        sub={t(per(kind, 'Each dot is one phone on one store: how many listings it has, and how far apart their prices are', 'Each dot is one laptop on one store: how many listings it has, and how far apart their prices are'))}>
        {comp.length ? (
          <div className="sellers">
            <ResponsiveContainer width="100%" height={280}>
              <ScatterChart margin={{ top: 8, right: 16, left: -6, bottom: 12 }}>
                <CartesianGrid stroke={C.grid} />
                <XAxis type="number" dataKey="x" name={t('Listings')} allowDecimals={false} {...axisProps}
                  label={{ value: t('Listings (sellers)'), position: 'insideBottom', offset: -8, fontSize: 12, fill: 'var(--muted)' }} />
                <YAxis type="number" dataKey="y" name={t('Price gap')} tickFormatter={(v) => `${v}%`} {...axisProps} width={44} />
                <ZAxis range={[70, 70]} />
                <Tooltip {...tooltipProps} cursor={{ strokeDasharray: '3 3' }}
                  formatter={(v, n) => (n === t('Price gap') ? `${pct(Number(v))}` : String(v))}
                  labelFormatter={() => ''}
                  content={({ active, payload }) => {
                    const p = active && payload?.[0]?.payload as { x: number; y: number; name: string } | undefined;
                    return p ? (
                      <div className="viz-tip"><b>{p.name}</b><span>{t('{n} listings', { n: p.x })} · {t('{pct} between cheapest and dearest', { pct: pct(p.y) })}</span></div>
                    ) : null;
                  }} />
                <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                <Scatter name={t('Amazon.eg')} data={scatter('amazon')} fill={C.amazon} stroke="var(--viz-surface)" strokeWidth={2} />
                <Scatter name={t('Noon')} data={scatter('noon')} fill={C.noon} stroke="var(--viz-surface)" strokeWidth={2} shape="diamond" />
              </ScatterChart>
            </ResponsiveContainer>
            <div className="crowded">
              <h3>{t('Most listed today')}</h3>
              <ol>
                {crowded.map((c) => (
                  <li key={`${c.product_key}-${c.platform_key}`}>
                    <Link to={itemPath(kind, c.product_key)}>{phone(c)}</Link>
                    <small><StoreTag store={c.platform_key} /> {t('{n} listings', { n: c.listings })} · {t('{a} to {b}', { a: egp(c.min_price), b: egp(c.max_price) })}</small>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        ) : <Empty />}
      </Card>
    </div>
  );
}

/* ------------------------------------------------------------------ Laptops: buying guide from today's offers */
// The warehouse's phone-only sections (generations, storage ladder, colours) mean nothing for laptops; what decides a
// laptop's price is its processor, graphics card and memory, which are in its model name ("LOQ Core i7-13650HX RTX
// 4060 16GB RAM"). These cards are worked out here from today's laptop offers (lowest price per laptop, new only).
const LAPTOP_BANDS: [string, number, number][] = [
  ['< 20K', 0, 20000], ['20–35K', 20000, 35000], ['35–50K', 35000, 50000], ['50–80K', 50000, 80000], ['80K +', 80000, Infinity],
];
const median = (xs: number[]) => {
  const a = [...xs].sort((x, y) => x - y);
  return a.length ? (a.length % 2 ? a[(a.length - 1) / 2] : (a[a.length / 2 - 1] + a[a.length / 2]) / 2) : 0;
};
export const gpuOf = (model: string) => {
  const m = model.match(/\b(RTX|GTX|RX|Quadro)\s*(A?\d{3,4}\w*)/i);
  return m ? `${m[1].toUpperCase()} ${m[2].toUpperCase()}` : 'Integrated';
};
export const cpuFamily = (model: string): string | null => {
  let m = model.match(/Core Ultra (X?\d)/i);
  if (m) return `Core Ultra ${m[1].toUpperCase()}`;
  if ((m = model.match(/(?:Core\s*)?\bi([3579])\b/i))) return `Core i${m[1]}`;          // "Core i7-13650HX", "i5-13420H"
  if ((m = model.match(/Core (\d) \d{3}/i))) return `Core ${m[1]}`;
  if (/Ryzen AI/i.test(model)) return 'Ryzen AI';
  if ((m = model.match(/Ryzen (\d)/i))) return `Ryzen ${m[1]}`;
  if ((m = model.match(/\b(M\d)( Pro| Max)?\b/))) return `Apple ${m[1]}${m[2] ?? ''}`;
  if (/Snapdragon/i.test(model)) return 'Snapdragon X';
  if (/Celeron|Pentium|Athlon|Intel N\d/i.test(model)) return 'Celeron / N-series';
  return null;
};
export const ramOf = (model: string) => {
  const m = model.match(/(\d+)\s*GB RAM/i) ?? model.match(/(\d+)\s*GB\s*$/i);      // the model name holds RAM, not storage
  return m ? Number(m[1]) : null;
};

type Spec = { name: string; median: number; from: number; n: number };
function bySpec(groups: ProductGroup[], key: (g: ProductGroup) => string | null, order?: (a: Spec, b: Spec) => number): Spec[] {
  const buckets = new Map<string, number[]>();
  for (const g of groups) {
    const k = key(g);
    if (k && g.cheapest?.price) (buckets.get(k) ?? buckets.set(k, []).get(k)!).push(g.cheapest.price);
  }
  return [...buckets.entries()].filter(([, xs]) => xs.length >= 2)
    .map(([name, xs]) => ({ name, median: median(xs), from: Math.min(...xs), n: xs.length }))
    .sort(order ?? ((a, b) => a.median - b.median));
}

function SpecBars({ rows }: { rows: Spec[] }) {
  if (!rows.length) return <Empty />;
  return (
    <ResponsiveContainer width="100%" height={Math.max(180, rows.length * 32 + 30)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 54, left: 8, bottom: 0 }}>
        <CartesianGrid horizontal={false} stroke={C.grid} />
        <XAxis type="number" tickFormatter={k} {...axisProps} />
        <YAxis type="category" dataKey="name" width={130} {...axisProps} />
        <Tooltip {...tooltipProps} formatter={(v, _n, p) => {
          const row = p?.payload as Spec;
          return [`${egp(Number(v))} · ${t('from {price}', { price: egp(row.from) })} · ${t('{n} laptops', { n: row.n })}`, t('Typical price')];
        }} />
        <Bar dataKey="median" name={t('Typical price')} fill={C.accent} radius={[0, 4, 4, 0]} maxBarSize={16}>
          <LabelList dataKey="median" position="right" formatter={(v) => k(Number(v))} style={{ fontSize: 12, fill: 'var(--sub)' }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function LaptopGuide() {
  const { groups, loading } = useLaptops();
  const fresh = useMemo(() => groups.filter((g) => g.condition === 'new' && g.cheapest?.price), [groups]);
  const bands = useMemo(() => LAPTOP_BANDS.map(([band, lo, hi]) => {
    const n = (s: Store) => groups.filter((g) => {
      const p = g.byStore[s]?.price;
      return p != null && p >= lo && p < hi;
    }).length;
    return { band, amazon: n('amazon'), noon: n('noon') };
  }), [groups]);
  const gpus = useMemo(() => bySpec(fresh, (g) => gpuOf(g.model), (a, b) =>
    (a.name === 'Integrated' ? -1 : b.name === 'Integrated' ? 1 : a.median - b.median)), [fresh]);
  const cpus = useMemo(() => bySpec(fresh, (g) => cpuFamily(g.model)), [fresh]);
  const rams = useMemo(() => bySpec(fresh, (g) => { const r = ramOf(g.model); return r ? `${r}GB` : null; },
    (a, b) => parseInt(a.name, 10) - parseInt(b.name, 10)), [fresh]);
  if (loading) return <>{[0, 1].map((i) => <div className="viz-card skeleton" key={i} />)}</>;
  return (
    <>
      <Card id="lbands" title={t('Laptops by budget')} sub={t('How many laptops each store has in each price range (lowest price per laptop)')}>
        {groups.length ? (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={bands} margin={{ top: 8, right: 8, left: -14, bottom: 0 }} barGap={2} barCategoryGap="26%">
              <CartesianGrid vertical={false} stroke={C.grid} />
              <XAxis dataKey="band" {...axisProps} />
              <YAxis allowDecimals={false} {...axisProps} />
              <Tooltip {...tooltipProps} labelFormatter={(b) => `EGP ${String(b)}`} />
              <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="amazon" name={t('Amazon.eg')} fill={C.amazon} radius={[4, 4, 0, 0]} maxBarSize={34}>
                <LabelList dataKey="amazon" position="top" style={{ fontSize: 12, fill: 'var(--sub)' }} />
              </Bar>
              <Bar dataKey="noon" name={t('Noon')} fill={C.noon} radius={[4, 4, 0, 0]} maxBarSize={34}>
                <LabelList dataKey="noon" position="top" style={{ fontSize: 12, fill: 'var(--sub)' }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </Card>
      <Card id="lgpu" title={t('What a graphics card adds')} sub={t('Typical price of a new laptop by its graphics card (half cost less, half more)')}>
        <SpecBars rows={gpus} />
      </Card>
      <Card id="lcpu" title={t('Price by processor')} sub={t('Typical price of a new laptop by processor family')}>
        <SpecBars rows={cpus} />
      </Card>
      <Card id="lram" title={t('Does more memory cost more?')} sub={t('Typical price of a new laptop by its memory (RAM)')}>
        <SpecBars rows={rams} />
      </Card>
    </>
  );
}

/* ------------------------------------------------------------------ Data monitor tab */
const REASONS: Record<string, string> = {
  missing_title: 'Missing title', missing_url: 'Missing link', invalid_url: 'Bad link', invalid_source: 'Unknown store',
  missing_product_id: 'Missing store id', missing_price: 'Missing price', price_out_of_range: 'Price out of range',
  invalid_currency: 'Wrong currency', missing_scraped_at: 'Missing read time', scraped_at_in_future: 'Read time in the future',
  invalid_rating: 'Bad rating', missing_brand: 'Missing brand', missing_model: 'Missing model', missing_storage: 'Missing storage',
};

function Monitor() {
  const kind = useKind();
  const [data, setData] = useState<Pipeline | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let alive = true;
    setData(null);
    productProvider.getPipeline(kind).then((d) => { if (alive) setData(d); }).catch(() => { if (alive) setFailed(true); });
    return () => { alive = false; };
  }, [kind]);
  if (failed) return <Empty>{t('The data monitor could not be loaded.')}</Empty>;
  if (!data) return <div className="viz-loading" aria-busy="true">{t('Loading…')}</div>;

  const rows = rowsPerDay(data);
  const runs = data.runs ?? [];
  const last = latestDataRun(runs);   // the run behind the newest day, not simply the newest run
  const reasons = Object.entries((data.quality_daily ?? []).reduce<Record<string, number>>((acc, q) => {
    acc[q.reason] = (acc[q.reason] ?? 0) + q.rows;
    return acc;
  }, {})).map(([reason, n]) => ({ reason: REASONS[reason] ? t(REASONS[reason]) : reason, n })).sort((a, b) => b.n - a.n).slice(0, 8);
  const lastDay = rows[rows.length - 1];
  // a day one store did not publish is partial, even when the run that wrote it says "ok" (it only saw one store)
  const partial = new Set(rows.filter((d) => !d.amazon || !d.noon).map((d) => d.dt));
  const runState = (r: (typeof runs)[number]) => {
    const days = rows.filter((d) => d.dt >= (r.first_day ?? '') && d.dt <= (r.last_day ?? '')).map((d) => d.dt);
    return r.status === 'ok' && days.some((d) => partial.has(d)) ? runStatus('missing_store') : runStatus(r.status);
  };

  return (
    <>
      <div className="kpi-row">
        <Kpi label={t('Last price update')} value={last ? t(runState(last).label) : '—'}
          note={last ? `${day(last.last_day ?? last.run_at)} · ${t('{n} listings kept', { n: last.valid_rows })}` : undefined} />
        <Kpi label={t('Listings set aside')} value={last ? pct(last.quarantine_rate * 100) : '—'}
          note={last ? t(per(kind, '{a} of {b} were not a phone, or had no price or storage', '{a} of {b} were not a laptop, or had no price or specs'), { a: last.quarantine_rows, b: last.cleaned_rows }) : undefined} />
        <Kpi label={t('Prices published, latest day')} value={lastDay ? lastDay.amazon + lastDay.noon : '—'}
          note={lastDay ? `${lastDay.label} · ${storeLabel('amazon')} ${lastDay.amazon} · ${storeLabel('noon')} ${lastDay.noon}` : undefined} />
        <Kpi label={t('Days collected')} value={rows.length} note={rows.length ? <>{t('{a} to {b}', { a: rows[0].label, b: lastDay?.label ?? '' })}{partial.size > 0 && <> · {t('{n} with one store missing', { n: partial.size })}</>}</> : undefined} />
      </div>
      <div className="viz-grid">
        <Card id="rows" wide title={t('Prices published per day and store')} sub={t('A missing bar means that store was not read that day')}>
          {rows.length ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={rows} margin={{ top: 8, right: 8, left: -10, bottom: 0 }} barGap={2} barCategoryGap="24%">
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="label" {...axisProps} minTickGap={8} />
                <YAxis allowDecimals={false} {...axisProps} />
                <Tooltip {...tooltipProps} />
                <Legend verticalAlign="top" align="left" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="amazon" name={t('Amazon.eg')} fill={C.amazon} radius={[4, 4, 0, 0]} maxBarSize={22} />
                <Bar dataKey="noon" name={t('Noon')} fill={C.noon} radius={[4, 4, 0, 0]} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          ) : <Empty />}
        </Card>
        <Card id="reasons" title={t('Why listings were set aside')} sub={t('All days, by the check that stopped them (a listing can fail more than one)')}>
          {data.quality_daily == null ? <Empty>{t('This chart appears after the next price update.')}</Empty> : reasons.length ? (
            <ResponsiveContainer width="100%" height={Math.max(160, reasons.length * 32 + 30)}>
              <BarChart data={reasons} layout="vertical" margin={{ top: 0, right: 36, left: 8, bottom: 0 }}>
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="reason" width={150} {...axisProps} />
                <Tooltip {...tooltipProps} formatter={(v) => [v, t('Listings')]} />
                <Bar dataKey="n" fill={C.accent} radius={[0, 4, 4, 0]} maxBarSize={16}>
                  <LabelList dataKey="n" position="right" style={{ fontSize: 12, fill: 'var(--sub)' }} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <Empty>{t('No listings were set aside.')}</Empty>}
        </Card>
        <Card id="runs" title={t('Recent price updates')} sub={t('Newest first. Kept and set aside count both stores together')}>
          {runs.length ? (
            <div className="table-wrap">
              <table className="viz-table">
                <thead><tr><th>{t('Update')}</th><th>{t('Days')}</th><th>{t('Kept')}</th><th>{t('Set aside')}</th><th>{t('Status')}</th></tr></thead>
                <tbody>
                  {runs.slice(0, 8).map((r) => (
                    <tr key={r.run_id}>
                      <td>{day(r.run_at)} <small>{r.run_at.slice(11, 16)} UTC</small></td>
                      <td>{r.first_day === r.last_day ? day(r.first_day ?? '') : t('{n} days', { n: r.days })}</td>
                      <td>{r.valid_rows}</td>
                      <td>{r.quarantine_rows} <small>({pct(r.quarantine_rate * 100)})</small></td>
                      <td><span className={`status ${runState(r).tone}`}>{t(runState(r).label)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Empty>{t('This table appears after the next price update.')}</Empty>}
        </Card>
      </div>
    </>
  );
}

function rowsPerDay(data: Pipeline) {
  const byDay = new Map<string, { dt: string; label: string; amazon: number; noon: number }>();
  for (const r of data.pipeline_daily ?? []) {
    const row = byDay.get(r.dt) ?? { dt: r.dt, label: day(r.dt), amazon: 0, noon: 0 };
    if (r.platform_key === 'amazon' || r.platform_key === 'noon') row[r.platform_key] = r.rows;
    byDay.set(r.dt, row);
  }
  return [...byDay.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, v]) => v);
}

/* ------------------------------------------------------------------ page */
export function Insights() {
  usePageTitle(t('Market insights'));
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find((t) => t.id === params.get('tab'))?.id ?? 'market') as Tab;
  const kind: Kind = params.get('category') === 'laptops' ? 'laptops' : 'phones';
  const [data, setData] = useState<InsightsData | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true;
    setData(null);
    setFailed(false);
    productProvider.getInsights(kind).then((d) => { if (alive) setData(d); }).catch((e) => {
      if (isApiMode) console.error('[CrossPrice] could not load insights:', e);
      if (alive) setFailed(true);
    });
    return () => { alive = false; };
  }, [kind]);
  const setKind = (k: Kind) => {
    const next = new URLSearchParams(params);
    if (k === 'phones') next.delete('category'); else next.set('category', k);
    next.delete('brand');                       // brands differ between phones and laptops
    setParams(next, { replace: true });
  };
  // laptops have no generation / storage-ladder / colour sections: not "still being prepared"
  const stillMissing = (data?.missing ?? []).filter((m) => kind === 'phones' || !PHONE_ONLY.includes(m));

  const latest = data?.market_daily?.length ? data.market_daily[data.market_daily.length - 1].dt : data?.stores?.[0]?.dt;
  const brand = params.get('brand') ?? 'all';
  const brandList = (data?.brand_summary ?? []).map((b) => b.brand);
  const setBrand = (b: string) => {
    const next = new URLSearchParams(params);
    if (b === 'all') next.delete('brand'); else next.set('brand', b);
    setParams(next, { replace: true });
  };
  /** The sections that are per phone, narrowed to one brand; store-wide sections stay as they are. */
  const shown = useMemo(() => {
    if (!data || brand === 'all') return data;
    const only = <T extends { brand?: string }>(rows: T[] | null) => rows && rows.filter((r) => r.brand === brand);
    return {
      ...data, price_moves: only(data.price_moves), generation_index: only(data.generation_index),
      storage_ladder: only(data.storage_ladder), condition_gap: only(data.condition_gap),
      color_premium: only(data.color_premium), competition: only(data.competition),
      brand_summary: only(data.brand_summary ?? null),
    };
  }, [data, brand]);

  return (
    <div className="container page insights">
      <div className="page-head">
        <div>
          <span className="breadcrumb"><Link to="/">{t('Home')}</Link> / {t('Insights')}</span>
          <h1>{t('Market insights')}</h1>
          <p>{latest ? t('What the daily prices say, up to {day}.', { day: day(latest) }) : t('What the daily prices say.')}</p>
        </div>
        <div className="insights-controls">
        <div className="tab-switch kind-switch" role="group" aria-label={t('Products')}>
          {(['phones', 'laptops'] as const).map((k) => (
            <button key={k} type="button" aria-pressed={kind === k} className={kind === k ? 'active' : ''} onClick={() => setKind(k)}>
              {t(k === 'phones' ? 'Phones' : 'Laptops')}
            </button>
          ))}
        </div>
        {brandList.length > 1 && tab !== 'monitor' && (
          <label className="brand-pick">
            <span>{t('Brand')}</span>
            <select value={brand} onChange={(e) => setBrand(e.target.value)} className="viz-select">
              <option value="all">{t('All brands')}</option>
              {brandList.map((b) => <option key={b}>{b}</option>)}
            </select>
          </label>
        )}
        <div className="tab-switch" role="tablist" aria-label={t('Insights sections')}>
          {TABS.map(({ id, label, icon: Icon }) => (
            <button key={id} role="tab" type="button" aria-selected={tab === id} className={tab === id ? 'active' : ''}
              onClick={() => {
                const next = new URLSearchParams(params);
                if (id === 'market') next.delete('tab'); else next.set('tab', id);
                setParams(next, { replace: true });
              }}>
              <Icon size={15} />{t(label)}
            </button>
          ))}
        </div>
        </div>
      </div>
      {brand !== 'all' && tab !== 'monitor' && (
        <div className="demo-notice"><InfoIcon size={15} /> {t('Showing {brand}. The store duel, average gap, stock and budget charts are for all brands.', { brand })}</div>
      )}

      {!isApiMode && (
        <div className="demo-notice"><InfoIcon size={15} /> {t('Live prices are not available right now, so these charts show sample numbers.')}</div>
      )}
      {data && stillMissing.length > 0 && (
        <div className="demo-notice"><PulseIcon size={15} /> {t('A few charts are still being prepared. They appear after the next daily price update.')}</div>
      )}

      <KindCtx.Provider value={kind}>
      {tab === 'monitor' ? <Monitor key={kind} /> : failed ? (
        <div className="empty-state"><h3>{t('Insights are not available right now')}</h3><p>{t('The warehouse could not be reached. Try again in a minute.')}</p></div>
      ) : !data || !shown ? (
        <div className="viz-grid" aria-busy="true">{[0, 1, 2, 3].map((i) => <div className="viz-card skeleton" key={i} />)}</div>
      ) : tab === 'guide' ? <Guide key={`${kind}-${brand}`} data={shown} /> : <Market key={`${kind}-${brand}`} data={shown} brandPicked={brand !== 'all'} />}
      </KindCtx.Provider>
    </div>
  );
}
