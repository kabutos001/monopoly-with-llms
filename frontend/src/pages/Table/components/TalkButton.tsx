import type { FC } from 'react';

import MicIcon from './MicIcon';
import MicWaveform from './MicWaveform';

interface TalkButtonProperties {
  talking: boolean;
  disabled: boolean;
  onToggle: () => void;
}

const TalkButton: FC<TalkButtonProperties> = ({ talking, disabled, onToggle }) => (
  <button
    type="button"
    aria-pressed={talking}
    aria-label={talking ? 'Stop and send' : 'Start speaking'}
    disabled={disabled}
    onClick={onToggle}
    className={`group relative flex size-48 shrink-0 items-center justify-center rounded-full transition select-none disabled:opacity-40 ${
      talking ? '' : 'opacity-90 hover:scale-105 hover:opacity-100 disabled:hover:scale-100'
    }`}
  >
    {talking ? (
      <>
        <MicWaveform />
        <span className="absolute -top-2 flex items-center gap-1.5 rounded-full bg-red-500/90 px-3 py-1 text-sm font-semibold tracking-wide text-white shadow-[0_0_16px_rgba(239,68,68,0.6)]">
          <span className="size-2 animate-pulse rounded-full bg-white" />
          REC
        </span>
      </>
    ) : (
      <span className="flex size-32 items-center justify-center rounded-full border border-stone-300 bg-white shadow-lg transition group-hover:border-red-500 group-hover:bg-red-500 group-hover:shadow-[0_0_24px_rgba(239,68,68,0.4)] group-disabled:group-hover:border-stone-300 group-disabled:group-hover:bg-white group-disabled:group-hover:shadow-lg">
        <MicIcon className="size-14 text-stone-500 transition group-hover:text-white group-disabled:group-hover:text-stone-500" />
      </span>
    )}
  </button>
);

export default TalkButton;
