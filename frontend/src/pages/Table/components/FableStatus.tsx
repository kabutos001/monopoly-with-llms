import type { FC } from 'react';

import type { GameMode } from '../../../types/game';

interface FableStatusProperties {
  mode: GameMode;
  thinking: boolean;
}

// ponytail: static mode has no Fable decisions yet; dynamic mode is Fable all the way.
const FableStatus: FC<FableStatusProperties> = ({ mode, thinking }) => (
  <div className="flex items-center justify-center gap-2 text-sm font-semibold text-emerald-700">
    <span
      className={`size-2.5 rounded-full ${
        mode === 'static'
          ? 'bg-stone-300'
          : thinking
            ? 'animate-pulse bg-emerald-500'
            : 'bg-emerald-600'
      }`}
    />
    {mode === 'static'
      ? 'Fable is not playing yet'
      : thinking
        ? 'Fable is thinking…'
        : 'Fable keeps the books'}
  </div>
);

export default FableStatus;
