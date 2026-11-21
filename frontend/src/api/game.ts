import type {
  BanterLine,
  GameEvent,
  GameMode,
  GameSnapshot,
  LogEntry,
  MetricRecord,
  NewGameSetup,
  Proposal,
} from '../types/game';
import { postAudio, postJson, request } from './client';

export const getGame = () => request<GameSnapshot>('/api/game');

/** Static mode: Haiku proposes events for a phrase; nothing is applied. */
export const proposeEvents = (text: string) =>
  request<Proposal>('/api/game/proposals', postJson({ text }));

/** Static mode: apply confirmed events, all or none. */
export const applyEvents = (events: GameEvent[]) =>
  request<GameSnapshot & { entries: LogEntry[] }>('/api/game/events', postJson(events));

/** Dynamic mode: Fable reads the phrase and its update is applied straight away. */
export const updateGame = (text: string) =>
  request<GameSnapshot & { entry: LogEntry }>('/api/game/updates', postJson({ text }));

export const switchMode = (mode: GameMode) =>
  request<GameSnapshot>('/api/game/mode', postJson({ mode }));

/** Drop an event (default: the last) and everything after it. */
export const undoEvents = (eventId?: number) =>
  request<GameSnapshot & { removed: LogEntry[] }>('/api/game/undo', postJson({ eventId }));

/** Static mode: Fable makes the decision waiting for it; its actions are applied. */
export const askFable = () =>
  request<GameSnapshot & { entries: LogEntry[] }>('/api/game/fable', { method: 'POST' });

export const addBanter = (audio: Blob) =>
  request<{ lines: BanterLine[] }>('/api/game/banter', postAudio(audio));

export const getMetrics = () => request<MetricRecord[]>('/api/game/metrics');

/** Archive the current game and start a new one. */
export const resetGame = (setup: NewGameSetup) =>
  request<GameSnapshot>('/api/game/reset', postJson(setup));
