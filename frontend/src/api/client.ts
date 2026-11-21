const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000';

/** Fetch a backend endpoint and unwrap `{ data }`, throwing the backend's message on errors. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, init);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.message || `${response.status} ${response.statusText}`);
  }
  return body.data as T;
}

export function postJson(body: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}

export function postAudio(audio: Blob): RequestInit {
  const form = new FormData();
  form.append('audio', audio, audio.type.includes('mp4') ? 'speech.mp4' : 'speech.webm');
  return { method: 'POST', body: form };
}

export { API_URL };
