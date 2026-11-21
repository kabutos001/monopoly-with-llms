import { synthesize } from '../../api/voice';
import { MIN_AUDIO_BYTES, SILENT_WAV } from './constants';

// One shared element, so the unlock from a button press carries over to later replies.
const player = new Audio();
let finishSpeaking: (() => void) | null = null;

/** Call during a click or key press so async playback is allowed later (Safari). */
export function unlockAudio(): void {
  if (!player.paused) return;
  player.src = SILENT_WAV;
  player.play().catch(() => undefined);
}

/** Speak `text` with the backend voice. Resolves when playback ends or is stopped. */
export async function speak(text: string): Promise<void> {
  const url = URL.createObjectURL(await synthesize(text));
  try {
    player.src = url;
    await new Promise<void>((resolve) => {
      finishSpeaking = resolve;
      player.onended = () => resolve();
      player.onerror = () => resolve();
      player.play().catch(() => resolve());
    });
  } finally {
    finishSpeaking = null;
    URL.revokeObjectURL(url);
  }
}

export function stopSpeaking(): void {
  player.pause();
  finishSpeaking?.();
}

/** Record from the microphone until the returned function is called. Taps are dropped. */
export async function startRecording(onAudio: (audio: Blob) => void): Promise<() => void> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => {
    if (event.data.size) chunks.push(event.data);
  };
  recorder.onstop = () => {
    stream.getTracks().forEach((track) => track.stop());
    const audio = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
    if (audio.size >= MIN_AUDIO_BYTES) onAudio(audio);
  };
  recorder.start();
  return () => {
    if (recorder.state !== 'inactive') recorder.stop();
  };
}

export function micError(error: unknown): string {
  const name = error instanceof Error ? error.name : '';
  if (name === 'NotAllowedError') return 'Microphone permission denied';
  if (name === 'NotFoundError') return 'No microphone found';
  return error instanceof Error ? error.message : 'Microphone unavailable';
}
