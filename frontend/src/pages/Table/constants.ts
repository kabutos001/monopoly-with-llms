import type { ColorGroup, EventSource, GameMode, TurnPhase } from '../../types/game';
import type { Axis, LogTab, RuleKey, Status, VoiceCommand } from './types';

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
  parser: 'text-violet-700',
  agent: 'text-emerald-700',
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
  idle: 'Click the mic to speak',
  transcribing: 'Transcribing…',
  parsing: 'The parser is reading the phrase…',
  thinking: 'The agent is working it out…',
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

export const MODE_CAPTION: Record<GameMode, string> = {
  static: 'The app keeps the books',
  dynamic: 'The agent keeps the books',
};

export const MODE_HINT: Record<GameMode, string> = {
  static: 'The app computes and checks the rules; the parser only parses, the table confirms.',
  dynamic: 'The agent works out what happened and keeps the books; undo is the only safety net.',
};

export const LOG_TABS: Record<LogTab, string> = {
  events: 'Event log',
  metrics: 'Metrics',
  expenses: 'Expenses',
};

export const MIN_AUDIO_BYTES = 1200; // shorter recordings are taps, not speech
export const BANTER_CHUNK_MS = 20_000;
export const METRICS_POLL_MS = 5_000;
// A tiny silent WAV; playing it during a click unlocks later audio playback (Safari).
export const SILENT_WAV =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';

export const LAYOUT_KEY = 'table-layout';
export const DEFAULT_LAYOUT = { left: 28, right: 28, top: 50 }; // ≈ 1fr / 1.6fr / 1fr
export const MIN_PANE = 12; // percent

export const DIVIDER_CLASS: Record<Axis, string> = {
  x: 'w-4 cursor-col-resize',
  y: 'h-4 cursor-row-resize',
};

export const GRIP_CLASS: Record<Axis, string> = {
  x: 'h-10 w-1',
  y: 'h-1 w-10',
};

export const MIN_PLAYERS = 2;
export const MAX_PLAYERS = 8;

/** House rules editable in the new-game dialog; bank stock keeps its default. */
export const RULE_LABEL: Partial<Record<RuleKey, string>> = {
  startingCash: 'Starting cash (€)',
  goSalary: 'GO salary (€)',
  doubleSalaryOnGo: 'Double salary landing on GO',
  freeParkingPot: 'Free Parking pot',
  auctions: 'Auctions',
  jailFine: 'Jail fine (€)',
  maxJailTurns: 'Tries to roll out of jail',
};

export const EVENT_TURNS_PER_PAGE = 50;
export const BANTER_TURNS_PER_PAGE = 10;

export const PAGER_BUTTON =
  'px-4 py-1.5 hover:bg-stone-100 hover:text-stone-800 disabled:opacity-30';

export const MIC_LEVEL_INTERVAL_MS = 60;
// Raise if the waveform bars barely move with your mic.
export const MIC_LEVEL_GAIN = 1;

export const WAVE_BARS = [
  'h-[calc(18%_+_min(1,_var(--mic-level,0)_*_0.7)_*_82%)]',
  'h-[calc(18%_+_min(1,_var(--mic-level,0)_*_1.1)_*_82%)]',
  'h-[calc(18%_+_min(1,_var(--mic-level,0)_*_1.5)_*_82%)]',
  'h-[calc(18%_+_min(1,_var(--mic-level,0)_*_1.1)_*_82%)]',
  'h-[calc(18%_+_min(1,_var(--mic-level,0)_*_0.7)_*_82%)]',
];
