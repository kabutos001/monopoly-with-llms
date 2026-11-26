import type { FC } from 'react';

import type { GameMode } from '../../../types/game';
import { MODE_CAPTION, MODE_HINT, MODE_LABEL } from '../constants';

interface ModeToggleProperties {
  mode: GameMode;
  disabled: boolean;
  onSwitch: (mode: GameMode) => void;
}

const MODES: GameMode[] = ['static', 'dynamic'];

const ModeToggle: FC<ModeToggleProperties> = ({ mode, disabled, onSwitch }) => (
  <div className="flex min-w-0 flex-col gap-1">
    <div
      className="flex h-9 overflow-hidden rounded-md border border-stone-300 text-sm"
      role="group"
    >
      {MODES.map((option) => (
        <button
          key={option}
          type="button"
          title={MODE_HINT[option]}
          aria-pressed={option === mode}
          disabled={disabled || option === mode}
          onClick={() => onSwitch(option)}
          className={`min-w-0 flex-1 truncate px-2 ${
            option === mode
              ? 'bg-stone-900 font-semibold text-white'
              : 'bg-white text-stone-700 hover:bg-stone-100 disabled:opacity-40'
          }`}
        >
          {MODE_LABEL[option]}
        </button>
      ))}
    </div>
    <p className="truncate text-center text-xs text-stone-500">{MODE_CAPTION[mode]}</p>
  </div>
);

export default ModeToggle;
