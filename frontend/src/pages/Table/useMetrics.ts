import { useEffect, useState } from 'react';

import { getMetrics } from '../../api/game';
import type { MetricRecord } from '../../types/game';
import { METRICS_POLL_MS } from './constants';

/** The metrics log, polled while `enabled` (the metrics tab is open). */
export function useMetrics(enabled: boolean): MetricRecord[] {
  const [metrics, setMetrics] = useState<MetricRecord[]>([]);

  useEffect(() => {
    if (!enabled) return;
    const load = () =>
      getMetrics()
        .then(setMetrics)
        .catch((error) => console.warn('Metrics failed', error));
    load();
    const timer = setInterval(load, METRICS_POLL_MS);
    return () => clearInterval(timer);
  }, [enabled]);

  return metrics;
}
