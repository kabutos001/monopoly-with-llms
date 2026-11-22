import type { FC } from 'react';

import type { MetricRecord } from '../../../types/game';
import { describeMetric } from '../utils';

interface MetricLineProperties {
  metric: MetricRecord;
}

const MetricLine: FC<MetricLineProperties> = ({ metric }) => {
  const failed = metric.outcome === 'failed' || metric.outcome === 'problem';

  return (
    <li title={metric.at} className="-mx-1 rounded px-1 hover:bg-stone-100">
      <div className={metric.kind === 'undo' ? 'text-red-700' : ''}>{describeMetric(metric)}</div>
      {metric.transcript && <div className="pl-4 text-stone-500">«{metric.transcript}»</div>}
      {metric.kind === 'phrase' && (
        <div className="pl-4 text-stone-500">
          {metric.mode === 'dynamic'
            ? `${metric.said ?? 0} said · ${metric.inferred ?? 0} inferred · ${metric.changes ?? 0} changes`
            : `${metric.events?.join(', ') || 'no events'} · ${metric.inferred ?? 0} by app`}
          {metric.awaitsAnswer && ' · awaits an answer'}
        </div>
      )}
      {metric.kind === 'decision' && metric.events && (
        <div className="pl-4 text-stone-500">{metric.events.join(', ')}</div>
      )}
      {failed && metric.problem && <div className="pl-4 text-red-700">{metric.problem}</div>}
      {metric.invariantProblems && (
        <div className="pl-4 text-amber-700">checker: {metric.invariantProblems}</div>
      )}
    </li>
  );
};

export default MetricLine;
