import type { FC } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import { SOURCE_COLOR } from '../constants';
import { describeEntry, formatChanges, isStateUpdate } from '../utils';
import StepList from './StepList';

interface EventLineProperties {
  entry: LogEntry;
  players: Player[];
}

const EventLine: FC<EventLineProperties> = ({ entry, players }) => {
  const { event, changes } = entry;

  return (
    <li title={`${event.type} · turn ${entry.turn} · ${event.timestamp}`}>
      <div>
        <span className="text-stone-400">#{event.id}</span>{' '}
        <span className={`font-semibold ${SOURCE_COLOR[event.source]}`}>{event.source}</span>{' '}
        {describeEntry(entry)}
      </div>
      {isStateUpdate(event) && (
        <div className="pl-8 text-stone-600">
          <div className="text-stone-400">«{event.transcript}»</div>
          <StepList steps={event.steps} />
          {event.question && <div className="text-amber-800">? {event.question}</div>}
        </div>
      )}
      {changes.length > 0 && (
        <div className="pl-8 text-stone-500">{formatChanges(changes, players)}</div>
      )}
    </li>
  );
};

export default EventLine;
