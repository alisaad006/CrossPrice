import { describe, expect, it } from 'vitest';
import { latestDataRun, runStatus } from '../src/lib/runs';
import type { RunRow } from '../src/types/insights';

const run = (run_id: string, run_at: string, last_day: string, status = 'ok'): RunRow => ({
  run_id, run_at, category: 'mobiles', first_day: last_day, last_day, days: 1,
  bronze_rows: 1, cleaned_rows: 1, valid_rows: 1, quarantine_rows: 0, quarantine_rate: 0, status,
});

describe('latestDataRun (Test3 #6)', () => {
  it('a re-run of an old day does not become the "last price update"', () => {
    const runs = [run('old-again', '2026-11-28T10:00:00', '2026-11-17'), run('nov27', '2026-11-27T12:05:38', '2026-11-27')];
    expect(latestDataRun(runs)?.run_id).toBe('nov27');
  });
  it('two runs of the newest day: the later one wins', () => {
    const runs = [run('b', '2026-11-27T14:00:00', '2026-11-27', 'partial'), run('a', '2026-11-27T12:00:00', '2026-11-27')];
    expect(latestDataRun(runs)?.run_id).toBe('b');
  });
  it('no runs', () => expect(latestDataRun([])).toBeUndefined());
});

describe('runStatus', () => {
  it('names the three gate results', () => {
    expect(runStatus('ok')).toEqual({ label: 'Done', tone: 'ok' });
    expect(runStatus('partial').tone).toBe('warn');
    expect(runStatus('failed_quality')).toEqual({ label: 'Failed', tone: 'bad' });
  });
});
