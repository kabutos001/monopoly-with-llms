import type { FC } from 'react';

import type { MicState } from '../types';

interface MicSwitchProperties {
  mic: MicState;
  disabled: boolean;
  onToggle: () => void;
}

const LABEL: Record<MicState, string> = {
  off: 'mic off',
  opening: 'mic…',
  on: 'mic on',
  denied: 'blocked',
};

const MicSwitch: FC<MicSwitchProperties> = ({ mic, disabled, onToggle }) => {
  const on = mic === 'on' || mic === 'opening';

  return (
    <div className="flex flex-col items-center gap-1">
      <button
        type="button"
        role="switch"
        aria-checked={mic === 'on'}
        aria-label="Microphone"
        title={mic === 'denied' ? 'Blocked: allow the microphone in the site settings' : undefined}
        onClick={onToggle}
        disabled={disabled || mic === 'opening'}
        className={`relative h-5 w-9 rounded-full transition-colors hover:opacity-80 disabled:opacity-40 ${on ? 'bg-stone-900' : 'bg-stone-300'}`}
      >
        <span
          className={`absolute top-0.5 left-0.5 size-4 rounded-full bg-white shadow transition-transform ${on ? 'translate-x-4' : ''}`}
        />
      </button>
      <span
        className={`w-14 text-center font-mono text-xs ${mic === 'denied' ? 'text-red-700' : 'text-stone-500'}`}
      >
        {LABEL[mic]}
      </span>
    </div>
  );
};

export default MicSwitch;
