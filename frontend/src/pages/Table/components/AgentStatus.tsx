import type { FC } from 'react';

import type { GameMode } from '../../../types/game';

interface AgentStatusProperties {
  mode: GameMode;
  thinking: boolean;
  /** Static mode: the decision waiting for Agent, or null. */
  decision: string | null;
  lastSpeech: string | null;
  disabled: boolean;
  onAsk: () => void;
}

function label(mode: GameMode, thinking: boolean, decision: string | null): string {
  if (thinking) return 'The agent is thinking…';
  if (mode === 'dynamic') return 'The agent keeps the books';
  return decision ? 'Waiting for the agent' : 'The agent waits for its turn';
}

const AgentStatus: FC<AgentStatusProperties> = ({
  mode,
  thinking,
  decision,
  lastSpeech,
  disabled,
  onAsk,
}) => (
  <div className="flex max-w-xl flex-col items-center gap-1 text-center text-sm">
    <div className="flex items-center gap-2 font-semibold text-emerald-700">
      <span
        className={`size-2.5 rounded-full ${thinking || decision ? 'animate-pulse bg-emerald-500' : 'bg-emerald-600'}`}
      />
      {label(mode, thinking, decision)}
      {decision && !thinking && (
        <button
          type="button"
          onClick={onAsk}
          disabled={disabled}
          title={decision}
          className="rounded border border-emerald-400 px-2 py-0.5 text-xs hover:bg-emerald-50 disabled:opacity-40"
        >
          Ask the agent
        </button>
      )}
    </div>
    {mode === 'static' && lastSpeech && <p className="text-stone-600">last: “{lastSpeech}”</p>}
  </div>
);

export default AgentStatus;
