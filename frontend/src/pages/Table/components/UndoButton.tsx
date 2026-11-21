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
      className="rounded-md border border-red-300 px-4 py-2 text-sm text-red-700 hover:bg-red-50 disabled:opacity-40"
    >
      {canUndo ? `Undo #${lastEntry.event.id}: ${describeEntry(lastEntry)}` : 'Nothing to undo'}
    </button>
  );
};

export default UndoButton;
