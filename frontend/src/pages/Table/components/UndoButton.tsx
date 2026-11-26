import type { FC } from 'react';

import type { LogEntry } from '../../../types/game';
import { describeEntry } from '../utils';

interface UndoButtonProperties {
  lastEntry: LogEntry | undefined;
  disabled: boolean;
  onUndo: () => void;
}

const UndoButton: FC<UndoButtonProperties> = ({ lastEntry, disabled, onUndo }) => {
  const canUndo = lastEntry && lastEntry.event.type !== 'game_started';

  return (
    <button
      type="button"
      onClick={onUndo}
      disabled={disabled || !canUndo}
      title={canUndo ? `Undo #${lastEntry.event.id}: ${describeEntry(lastEntry)}` : undefined}
      className="h-9 min-w-0 truncate rounded-md border border-red-300 px-2 text-sm text-red-700 tabular-nums hover:bg-red-50 disabled:opacity-40"
    >
      {canUndo ? `⟲ Undo #${lastEntry.event.id}` : 'Nothing to undo'}
    </button>
  );
};

export default UndoButton;
