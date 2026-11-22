import type { FC } from 'react';

import type { LogEntry } from '../../../types/game';
import { isStateUpdate } from '../utils';

interface AgentReplyCardProperties {
  entry: LogEntry | undefined;
}

/** Dynamic mode: the table's phrase and Agent's answer. Amber while it awaits an answer. */
const AgentReplyCard: FC<AgentReplyCardProperties> = ({ entry }) => {
  if (!entry || !isStateUpdate(entry.event)) {
    return (
      <div className="w-full max-w-xl rounded-lg border border-dashed border-emerald-300 p-5 text-center text-stone-400">
        Tell the agent what happened. It works out the rest.
      </div>
    );
  }

  const { event } = entry;
  const waiting = event.awaitsAnswer;

  return (
    <div
      className={`w-full max-w-xl rounded-lg border-2 p-5 ${waiting ? 'border-amber-400 bg-amber-50' : 'border-emerald-400 bg-emerald-50'}`}
    >
      <div
        className={`text-xs font-semibold tracking-widest uppercase ${waiting ? 'text-amber-800' : 'text-emerald-800'}`}
      >
        Agent · #{event.id} · {waiting ? 'waiting for an answer' : 'applied'}
      </div>
      <p className="mt-1 text-sm text-stone-500">«{event.transcript}»</p>
      {event.summary && <p className="mt-3 text-xl">“{event.summary}”</p>}
    </div>
  );
};

export default AgentReplyCard;
