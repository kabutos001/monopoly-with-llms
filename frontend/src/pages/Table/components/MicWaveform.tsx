import type { FC } from 'react';

import { WAVE_BARS } from '../constants';

const MicWaveform: FC = () => (
  <>
    <span className="absolute inset-0 scale-[calc(1_+_var(--mic-level,0)_*_0.6)] rounded-full bg-red-500/15 transition-transform" />
    <span className="absolute inset-0 scale-[calc(1_+_var(--mic-level,0)_*_0.3)] rounded-full bg-red-500/10 transition-transform" />
    <span className="flex h-28 items-end gap-2">
      {WAVE_BARS.map((height, index) => (
        <span
          key={index}
          className={`w-3 rounded-full bg-red-400 transition-[height] duration-75 ${height}`}
        />
      ))}
    </span>
  </>
);

export default MicWaveform;
