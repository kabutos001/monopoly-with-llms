import { type FC, useState } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import { EVENT_TURNS_PER_PAGE, PAGER_BUTTON } from '../constants';
import type { LogTab } from '../types';
import { useMetrics } from '../useMetrics';
import { useScrollToBottom } from '../useScrollToBottom';
import { useTurnPages } from '../useTurnPages';
import { topVisibleTurn } from '../utils';
import EventLine from './EventLine';
import ExpensesTable from './ExpensesTable';
import LogTabs from './LogTabs';
import MetricsLog from './MetricsLog';
import Panel from './Panel';
import TurnPager from './TurnPager';

interface EventLogProperties {
  log: LogEntry[];
  players: Player[];
  onUndoTo: (eventId: number) => void;
  onShowBanter: (turn: number) => void;
}

const EventLog: FC<EventLogProperties> = ({ log, players, onUndoTo, onShowBanter }) => {
  const [tab, setTab] = useState<LogTab>('events');
  const pages = useTurnPages(log, EVENT_TURNS_PER_PAGE);
  const metrics = useMetrics(tab === 'metrics');
  const count = { events: log.length, metrics: metrics.length, expenses: 0 }[tab];
  const bodyRef = useScrollToBottom<HTMLDivElement>(`${tab}:${count}:${pages.page}`);

  function showBanter() {
    const container = bodyRef.current;
    onShowBanter((container ? topVisibleTurn(container) : null) ?? pages.toTurn);
  }

  return (
    <Panel
      title={<LogTabs tab={tab} onChange={setTab} />}
      bodyRef={bodyRef}
      footer={
        tab === 'events' && (
          <TurnPager pages={pages}>
            <button
              type="button"
              onClick={showBanter}
              title="Show the banter from the top-most turn in view"
              className={PAGER_BUTTON}
            >
              banter ↓
            </button>
          </TurnPager>
        )
      }
    >
      {tab === 'events' ? (
        <ol className="flex flex-col gap-1.5 font-mono text-sm">
          {pages.items.map((entry) => (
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
