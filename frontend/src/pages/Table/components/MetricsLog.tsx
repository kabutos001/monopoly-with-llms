import type { FC } from 'react';

import type { MetricRecord } from '../../../types/game';
import { summarizeMetrics } from '../utils';
import MetricLine from './MetricLine';

interface MetricsLogProperties {
  metrics: MetricRecord[];
}

/** Per-phrase latency, tokens and outcomes, plus undos. Not needed to play. */
const MetricsLog: FC<MetricsLogProperties> = ({ metrics }) => (
  <div className="flex flex-col gap-2 font-mono text-xs">
    <div className="font-semibold text-stone-600">{summarizeMetrics(metrics)}</div>
    <ol className="flex flex-col gap-1.5">
      {metrics.map((metric) => (
        <MetricLine key={metric.at} metric={metric} />
      ))}
    </ol>
  </div>
);

export default MetricsLog;
