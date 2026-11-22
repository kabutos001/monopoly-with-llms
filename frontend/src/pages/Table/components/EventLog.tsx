import { type FC, useState } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import type { LogTab } from '../types';
import { useMetrics } from '../useMetrics';
import { useScrollToBottom } from '../useScrollToBottom';
import EventLine from './EventLine';
import ExpensesTable from './ExpensesTable';
import LogTabs from './LogTabs';
import MetricsLog from './MetricsLog';
import Panel from './Panel';

interface EventLogProperties {
  log: LogEntry[];
  players: Player[];
  onUndoTo: (eventId: number) => void;
}

const EventLog: FC<EventLogProperties> = ({ log, players, onUndoTo }) => {
  const [tab, setTab] = useState<LogTab>('events');
  const metrics = useMetrics(tab === 'metrics');
  const count = { events: log.length, metrics: metrics.length, expenses: 0 }[tab];
  const bodyRef = useScrollToBottom<HTMLDivElement>(`${tab}:${count}`);

  return (
    <Panel title={<LogTabs tab={tab} onChange={setTab} />} bodyRef={bodyRef}>
      {tab === 'events' ? (
        <ol className="flex flex-col gap-1.5 font-mono text-sm">
          {log.map((entry) => (
            <EventLine key={entry.event.id} entry={entry} players={players} onUndoTo={onUndoTo} />
          ))}
        </ol>
      ) : tab === 'metrics' ? (
        <MetricsLog metrics={metrics} />
      ) : (
        <ExpensesTable players={players} />
      )}
    </Panel>
  );
};

export default EventLog;
