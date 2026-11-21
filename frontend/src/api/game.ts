import type {
  BanterLine,
  GameEvent,
  GameMode,
  GameSnapshot,
  LogEntry,
  MetricRecord,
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

export const undoLastEvent = () =>
  request<GameSnapshot & { removed: LogEntry }>('/api/game/undo', { method: 'POST' });

export const addBanter = (audio: Blob) =>
  request<{ lines: BanterLine[] }>('/api/game/banter', postAudio(audio));

export const getMetrics = () => request<MetricRecord[]>('/api/game/metrics');
