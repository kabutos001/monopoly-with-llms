import type { Dispatch, FC } from 'react';

import type { NewGameAction } from '../types';

interface PlayerRowProperties {
  index: number;
  name: string;
  isAgent: boolean;
  isFirst: boolean;
  isLast: boolean;
  canRemove: boolean;
  dispatch: Dispatch<NewGameAction>;
}

const ICON_BUTTON = 'rounded px-2 text-stone-500 hover:bg-stone-100 disabled:opacity-30';

/** One seat: turn number, name, the AI choice, and order/remove buttons. */
const PlayerRow: FC<PlayerRowProperties> = ({
  index,
  name,
  isAgent,
  isFirst,
  isLast,
  canRemove,
  dispatch,
}) => (
  <li className="flex items-center gap-2">
    <span className="w-5 text-right font-mono text-stone-400">{index + 1}</span>
    <input
      value={name}
      onChange={(event) => dispatch({ type: 'NAME_SET', index, name: event.target.value })}
      maxLength={30}
      placeholder="Name"
      aria-label={`Player ${index + 1} name`}
      className="min-w-0 flex-1 rounded-md border border-stone-300 px-2 py-1 hover:border-stone-400"
    />
    <label className="flex cursor-pointer items-center gap-1 text-sm text-emerald-700">
      <input
        type="radio"
        name="agent"
        checked={isAgent}
        onChange={() => dispatch({ type: 'AGENT_SET', index })}
      />
      AI
    </label>
    <button
      type="button"
      onClick={() => dispatch({ type: 'PLAYER_MOVED', index, by: -1 })}
      disabled={isFirst}
      aria-label="Move up"
      className={ICON_BUTTON}
    >
      ↑
    </button>
    <button
      type="button"
      onClick={() => dispatch({ type: 'PLAYER_MOVED', index, by: 1 })}
      disabled={isLast}
      aria-label="Move down"
      className={ICON_BUTTON}
    >
      ↓
    </button>
    <button
      type="button"
      onClick={() => dispatch({ type: 'PLAYER_REMOVED', index })}
      disabled={!canRemove}
      aria-label="Remove player"
      className={ICON_BUTTON}
    >
      ✕
    </button>
  </li>
);

export default PlayerRow;
