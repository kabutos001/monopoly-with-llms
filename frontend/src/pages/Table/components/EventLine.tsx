import type { FC } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import { SOURCE_COLOR } from '../constants';
import { describeEntry, isStateUpdate } from '../utils';
import EventDetails from './EventDetails';

interface EventLineProperties {
  entry: LogEntry;
  players: Player[];
  onUndoTo: (eventId: number) => void;
}

/** One event as a title line; its phrase, steps and changes fold out on click. */
const EventLine: FC<EventLineProperties> = ({ entry, players, onUndoTo }) => {
  const { event, changes } = entry;
  const update = isStateUpdate(event) ? event : null;
  const hasDetails = changes.length > 0 || update !== null;
  const title = (
    <>
      <span className="text-stone-400">#{event.id}</span>{' '}
      <span className={`font-semibold ${SOURCE_COLOR[event.source]}`}>{event.source}</span>{' '}
      <span className={update?.awaitsAnswer ? 'text-amber-800' : ''}>{describeEntry(entry)}</span>
    </>
  );

  return (
    <li
      data-turn={entry.turn}
      className="group relative -mx-1 rounded px-1 hover:bg-stone-100"
      title={`${event.type} · turn ${entry.turn} · ${event.timestamp}`}
    >
      {event.type !== 'game_started' && (
        <button
          type="button"
          onClick={() => onUndoTo(event.id)}
          title={`Undo #${event.id} and everything after it`}
          className="absolute top-0 right-1 bg-stone-100 pl-2 text-red-700 opacity-0 group-hover:opacity-100 hover:underline focus:opacity-100"
        >
          ⟲ undo to here
        </button>
      )}
      {hasDetails ? (
        <details className="group/details">
          <summary className="cursor-pointer list-none [&::-webkit-details-marker]:hidden">
            <span className="inline-block w-3 text-stone-400 group-open/details:rotate-90">▸</span>
            {title}
          </summary>
          <EventDetails entry={entry} players={players} />
        </details>
      ) : (
        <div>
          <span className="inline-block w-3" />
          {title}
        </div>
      )}
    </li>
  );
};

export default EventLine;
