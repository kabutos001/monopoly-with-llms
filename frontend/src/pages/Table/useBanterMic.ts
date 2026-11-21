import { useEffect, useRef } from 'react';

import { startRecording } from './audio';
import { BANTER_CHUNK_MS } from './constants';

/** While `active`, record the table in chunks and hand each chunk to `onAudio`. */
export function useBanterMic(active: boolean, onAudio: (audio: Blob) => void): void {
  const onAudioRef = useRef(onAudio);
  useEffect(() => {
    onAudioRef.current = onAudio;
  });

  useEffect(() => {
    if (!active) return;
    let stop: (() => void) | null = null;
    let cancelled = false;

    // ponytail: each chunk is a separate recording, so words at chunk edges can be cut.
    const nextChunk = async () => {
      stop?.();
      stop = null;
      try {
        const stopNext = await startRecording((audio) => onAudioRef.current(audio));
        if (cancelled) stopNext();
        else stop = stopNext;
      } catch (error) {
        console.warn('Banter mic unavailable', error);
      }
    };

    void nextChunk();
    const timer = window.setInterval(() => void nextChunk(), BANTER_CHUNK_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      stop?.();
    };
  }, [active]);
}
