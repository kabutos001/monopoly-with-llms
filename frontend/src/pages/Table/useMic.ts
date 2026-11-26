import { useEffect, useState } from 'react';

import { closeMic, openMic } from './audio';
import type { MicState } from './types';

export function useMic(): { mic: MicState; toggleMic: () => void } {
  const [mic, setMic] = useState<MicState>('off');

  async function open() {
    setMic('opening');
    try {
      const stream = await openMic();
      stream.getTracks()[0]?.addEventListener('ended', () => {
        closeMic();
        setMic('off');
      });
      setMic('on');
    } catch {
      setMic('denied');
    }
  }

  useEffect(() => closeMic, []);

  function toggleMic() {
    if (mic === 'opening') return;
    if (mic !== 'on') return void open();
    closeMic();
    setMic('off');
  }

  return { mic, toggleMic };
}
