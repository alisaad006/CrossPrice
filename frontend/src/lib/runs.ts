import type { RunRow } from '../types/insights';

/** The run that produced the newest day of data (Test3 #6). `runs` comes newest run first, so taking
 *  runs[0] showed an old day after someone re-ran it (re-running 17 Nov after 27 Nov showed 17 Nov). */
export function latestDataRun(runs: RunRow[]): RunRow | undefined {
  let best: RunRow | undefined;
  for (const r of runs) {
    const d = r.last_day ?? '';
    const bd = best?.last_day ?? '';
    if (!best || d > bd || (d === bd && r.run_at > best.run_at)) best = r;
  }
  return best;
}

/** ok: both stores written · partial: one store was held back by the quality gate · failed_quality: none. */
export function runStatus(status: string): { label: string; tone: 'ok' | 'warn' | 'bad' } {
  if (status === 'ok') return { label: 'Done', tone: 'ok' };
  if (status === 'partial') return { label: 'One store held back', tone: 'warn' };
  if (status === 'missing_store') return { label: 'One store missing', tone: 'warn' };   // derived from pipeline_daily
  return { label: 'Failed', tone: 'bad' };
}
