import type { ColorGroup, EventSource, GameMode, TurnPhase } from '../../types/game';
import type { LogTab, Status, VoiceCommand } from './types';

export const GROUP_ORDER: ColorGroup[] = [
  'brown',
  'light-blue',
  'pink',
  'orange',
  'red',
  'yellow',
  'green',
  'dark-blue',
  'station',
  'utility',
];

export const GROUP_SWATCH: Record<ColorGroup, string> = {
  brown: 'bg-amber-800',
  'light-blue': 'bg-sky-300',
  pink: 'bg-pink-500',
  orange: 'bg-orange-500',
  red: 'bg-red-600',
  yellow: 'bg-yellow-400',
  green: 'bg-green-600',
  'dark-blue': 'bg-blue-800',
  station: 'bg-stone-800',
  utility: 'bg-stone-400',
};

export const SOURCE_COLOR: Record<EventSource, string> = {
  human: 'text-sky-700',
  haiku: 'text-violet-700',
  fable: 'text-emerald-700',
  app: 'text-stone-500',
};

/** Speaker colours, assigned by player order. */
export const PLAYER_COLORS = [
  'text-rose-700',
  'text-blue-700',
  'text-emerald-700',
  'text-amber-700',
  'text-fuchsia-700',
  'text-cyan-700',
];

export const PHASE_LABEL: Record<TurnPhase, string> = {
  'pre-roll': 'PRE-ROLL',
  'post-move': 'POST-MOVE',
};

export const STATUS_LABEL: Record<Status, string> = {
  loading: 'Loading game…',
  idle: 'Ready',
  transcribing: 'Transcribing…',
  parsing: 'Haiku is reading the phrase…',
  thinking: 'Fable is working it out…',
  applying: 'Applying…',
  speaking: 'Speaking…',
};

/** Short spoken replies that answer a readback instead of starting a new event. */
export const VOICE_COMMANDS: Record<VoiceCommand, string[]> = {
  confirm: [
    'ja',
    'jawohl',
    'jep',
    'genau',
    'richtig',
    'korrekt',
    'stimmt',
    'bestätigt',
    'bestätigen',
    'ok',
    'okay',
    'yes',
    'yep',
    'correct',
    'confirm',
  ],
  reject: ['nein', 'falsch', 'stimmt nicht', 'verwerfen', 'no', 'nope', 'wrong', 'reject'],
  undo: ['rückgängig', 'zurücknehmen', 'undo'],
};

/** App-generated speech (German, like the board). */
export const SPOKEN = {
  confirmed: 'Bestätigt.',
  rejected: 'Verworfen.',
  undone: 'Rückgängig gemacht:',
  question: 'Bestätigen?',
  problem: 'Problem:',
  failed: 'Das hat nicht geklappt, siehe Bildschirm.',
};

export const MODE_LABEL: Record<GameMode, string> = {
  static: 'Static',
  dynamic: 'Dynamic',
};

export const MODE_HINT: Record<GameMode, string> = {
  static: 'The app computes and checks the rules; Haiku only parses, the table confirms.',
  dynamic: 'Fable works out what happened and keeps the books; undo is the only safety net.',
};

export const LOG_TABS: Record<LogTab, string> = {
  events: 'Event log',
  metrics: 'Metrics',
};

export const MIN_AUDIO_BYTES = 1200; // shorter recordings are taps, not speech
export const BANTER_CHUNK_MS = 20_000;
export const METRICS_POLL_MS = 5_000;
// A tiny silent WAV; playing it during a click unlocks later audio playback (Safari).
export const SILENT_WAV =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';
