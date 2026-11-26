import type { FC } from 'react';

import { STATUS_LABEL } from '../constants';
import type { TableState } from '../types';

interface VoiceStatusProperties {
  table: TableState;
}

const VoiceStatus: FC<VoiceStatusProperties> = ({ table }) => (
  <div className="w-full max-w-xl text-center text-sm" aria-live="polite">
    <div className="text-stone-500">
      {table.talking
        ? 'Listening… click again to send, or cancel to edit the words first'
        : STATUS_LABEL[table.status]}
    </div>
    {table.transcript && <div className="mt-1 text-stone-700">Heard: «{table.transcript}»</div>}
    {table.error && <div className="mt-1 text-red-700">{table.error}</div>}
  </div>
);

export default VoiceStatus;
