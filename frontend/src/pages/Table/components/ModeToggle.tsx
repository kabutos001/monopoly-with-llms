import type { FC } from 'react';

import type { GameMode } from '../../../types/game';
import { MODE_HINT, MODE_LABEL } from '../constants';

interface ModeToggleProperties {
  mode: GameMode;
  disabled: boolean;
  onSwitch: (mode: GameMode) => void;
}

const MODES: GameMode[] = ['static', 'dynamic'];

/** Who keeps the books: the app's rules engine or Fable. */
const ModeToggle: FC<ModeToggleProperties> = ({ mode, disabled, onSwitch }) => (
  <div className="flex overflow-hidden rounded-md border border-stone-300 text-sm" role="group">
    {MODES.map((option) => (
      <button
        key={option}
        type="button"
        title={MODE_HINT[option]}
        aria-pressed={option === mode}
        disabled={disabled || option === mode}
        onClick={() => onSwitch(option)}
        className={`px-3 py-1.5 ${
          option === mode
            ? 'bg-stone-900 font-semibold text-white'
            : 'bg-white text-stone-700 hover:bg-stone-100 disabled:opacity-40'
        }`}
      >
        {MODE_LABEL[option]}
      </button>
    ))}
  </div>
);

export default ModeToggle;
