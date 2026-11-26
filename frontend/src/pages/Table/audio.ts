import { synthesize } from '../../api/voice';
import { MIC_LEVEL_GAIN, MIC_LEVEL_INTERVAL_MS, MIN_AUDIO_BYTES, SILENT_WAV } from './constants';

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

// A CSS variable rather than React state, so the waveform animates without re-rendering.
function watchLevel(stream: MediaStream): () => void {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  context.createMediaStreamSource(stream).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  const root = document.documentElement.style;
  const timer = window.setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length);
    root.setProperty('--mic-level', String(rms * MIC_LEVEL_GAIN));
  }, MIC_LEVEL_INTERVAL_MS);
  return () => {
    window.clearInterval(timer);
    root.removeProperty('--mic-level');
    void context.close();
  };
}

// Shared by all recordings, so the browser asks for the mic once rather than per recording.
let mic: Promise<MediaStream> | null = null;

export function openMic(): Promise<MediaStream> {
  mic ??= navigator.mediaDevices.getUserMedia({ audio: true }).catch((error: unknown) => {
    mic = null;
    throw error;
  });
  return mic;
}

export function closeMic(): void {
  const closing = mic;
  mic = null;
  closing
    ?.then((stream) => stream.getTracks().forEach((track) => track.stop()))
    .catch(() => undefined);
}

export async function startRecording(onAudio: (audio: Blob) => void): Promise<() => void> {
  if (!mic) throw new Error('The microphone is off: switch it on next to the mic button');
  const stream = await mic;
  const stopWatching = watchLevel(stream);
  const recorder = new MediaRecorder(stream);
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => {
    if (event.data.size) chunks.push(event.data);
  };
  recorder.onstop = () => {
    stopWatching();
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
