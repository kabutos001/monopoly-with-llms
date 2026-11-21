// Game types. Mirror backend/app/game/state.py, events.py and app/game_store.py (camelCase JSON).

/** app: inferred by the app, e.g. a turn end implied by the next player's roll. */
export type EventSource = 'human' | 'haiku' | 'fable' | 'app';

/** static: the app computes and enforces the rules. dynamic: Fable keeps the books. */
export type GameMode = 'static' | 'dynamic';

export type TurnPhase = 'pre-roll' | 'post-move';

export type ColorGroup =
  | 'brown'
  | 'light-blue'
  | 'pink'
  | 'orange'
  | 'red'
  | 'yellow'
  | 'green'
  | 'dark-blue'
  | 'station'
  | 'utility';

export interface Square {
  name: string;
  group?: ColorGroup;
}

export interface HouseRules {
  startingCash: number;
  goSalary: number;
  doubleSalaryOnGo: boolean;
  freeParkingPot: boolean;
  auctions: boolean;
  jailFine: number;
  maxJailTurns: number;
  bankHouses: number;
  bankHotels: number;
}

export interface Player {
  id: string;
  name: string;
  isFable: boolean;
  cash: number;
  position: number;
  inJail: boolean;
  jailTurns: number;
  jailCards: number;
  bankrupt: boolean;
}

export interface PropertyState {
  owner: string;
  /** 0–4 houses, 5 = hotel. */
  houses: number;
  mortgaged: boolean;
}

export interface Bank {
  houses: number;
  hotels: number;
  freeParkingPot: number;
  balance: number;
}

export interface Pending {
  kind: 'buy' | 'auction';
  square: number;
  player: string | null;
}

export interface GameState {
  rules: HouseRules;
  players: Player[];
  /** Owned squares only, keyed by board index. */
  properties: Record<string, PropertyState>;
  bank: Bank;
  turn: number;
  currentPlayer: string;
  phase: TurnPhase;
  doublesCount: number;
  lastRoll: [number, number] | null;
  pending: Pending | null;
  fableNotes: string;
  mode: GameMode;
}

export interface GameEvent {
  id: number;
  timestamp: string;
  source: EventSource;
  summary: string;
  type: string;
  /** Type-specific fields (player, dice, square, …). */
  [field: string]: unknown;
}

export interface EventChange {
  /** Player id, 'bank' or 'square:<index>'. */
  target: string;
  field: string;
  before: number | string | boolean | null;
  after: number | string | boolean | null;
}

export interface LogEntry {
  event: GameEvent;
  turn: number;
  changes: EventChange[];
}

export interface BanterLine {
  id: number;
  turn: number;
  speaker: string;
  text: string;
}

export interface GameSnapshot {
  state: GameState;
  log: LogEntry[];
  banter: BanterLine[];
}

export interface Step {
  text: string;
  kind: 'said' | 'inferred';
}

export interface StateChange {
  target: string;
  field: string;
  value: unknown;
}

/** Dynamic mode: Fable's reading of one phrase, applied as given. Summary is its speech. */
export interface StateUpdatedEvent extends GameEvent {
  type: 'state_updated';
  transcript: string;
  steps: Step[];
  changes: StateChange[];
  question: string | null;
  notes: string | null;
}

/** One line of the metrics log: a phrase (either mode) or an undo. */
export interface MetricRecord {
  at: string;
  kind: 'phrase' | 'undo';
  mode: GameMode;
  model?: string;
  transcript?: string | null;
  latencyMs?: number;
  attempts?: number;
  inputTokens?: number;
  cacheReadTokens?: number;
  outputTokens?: number;
  outcome?: 'proposed' | 'problem' | 'applied' | 'failed';
  problem?: string | null;
  events?: string[];
  said?: number;
  inferred?: number;
  changes?: number;
  question?: string | null;
  invariantProblems?: string | null;
  removed?: string;
  secondsAfter?: number;
}

/** Haiku's reading of a phrase, checked against the state but not applied. */
export interface Proposal {
  /** In order; may include app-inferred events (source 'app'). */
  events: GameEvent[];
  readback: string;
  changes: EventChange[];
  problem: string | null;
}
