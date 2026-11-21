import { API_URL, postAudio, postJson, request } from './client';

export async function transcribe(audio: Blob): Promise<string> {
  const { text } = await request<{ text: string }>('/api/voice/stt', postAudio(audio));
  return text;
}

/** Spoken MP3 for `text` (ElevenLabs via the backend). */
export async function synthesize(text: string): Promise<Blob> {
  const response = await fetch(`${API_URL}/api/voice/tts`, postJson({ text }));
  if (!response.ok) throw new Error(`Text-to-speech failed (${response.status})`);
  return response.blob();
}
