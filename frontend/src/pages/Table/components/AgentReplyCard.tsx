import type { FC } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import { formatChanges, isStateUpdate } from '../utils';
import StepList from './StepList';

interface AgentReplyCardProperties {
  entry: LogEntry | undefined;
  players: Player[];
}

/** Dynamic mode: Agent's latest update, already applied. Undo is the way back. */
const AgentReplyCard: FC<AgentReplyCardProperties> = ({ entry, players }) => {
  if (!entry || !isStateUpdate(entry.event)) {
    return (
      <div className="w-full max-w-xl rounded-lg border border-dashed border-emerald-300 p-5 text-center text-stone-400">
        Tell the agent what happened. It works out the rest.
      </div>
    );
  }

  const { event, changes } = entry;

  return (
    <div className="w-full max-w-xl rounded-lg border-2 border-emerald-400 bg-emerald-50 p-5">
      <div className="text-xs font-semibold tracking-widest text-emerald-800 uppercase">
        Agent · #{event.id} · applied
      </div>
      <p className="mt-1 text-sm text-stone-500">«{event.transcript}»</p>
      {event.summary && <p className="mt-3 text-xl">“{event.summary}”</p>}
      {event.steps.length > 0 && (
        <div className="mt-3 text-sm">
          <StepList steps={event.steps} />
        </div>
      )}
      {changes.length > 0 && (
        <p className="mt-2 font-mono text-sm text-stone-600">{formatChanges(changes, players)}</p>
      )}
      {event.question && (
        <p className="mt-3 font-semibold text-amber-800">Agent fragt: {event.question}</p>
      )}
    </div>
  );
};

export default AgentReplyCard;
