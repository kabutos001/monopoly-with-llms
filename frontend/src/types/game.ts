// Game types. Mirror backend/app/game/state.py, events.py and app/game_store.py (camelCase JSON).

/** app: inferred by the app, e.g. a turn end implied by the next player's roll. */
export type EventSource = 'human' | 'parser' | 'agent' | 'app';

/** static: the app computes and enforces the rules. dynamic: Agent keeps the books. */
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

/** Options for a new game: names in turn order, which one is Agent, and the house rules. */
export interface NewGameSetup {
  players: string[];
  agent: string;
  rules: HouseRules;
}

export interface Player {
  id: string;
  name: string;
  isAgent: boolean;
  cash: number;
  position: number;
  inJail: boolean;
  jailTurns: number;
  jailCards: number;
  bankrupt: boolean;
  /** Finishing place once out; 1 for the last one standing. */
  place: number | null;
  /** Running totals of what the player paid the bank and the Free Parking pot. */
  paidToBank: number;
  paidToPot: number;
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
  /** Auctions: highest bid so far and who made it. */
  bid: number;
  bidder: string | null;
}

export interface TradeSide {
  cash: number;
  squares: number[];
  jailCards: number;
}

/** An open offer from `player` to `partner`, waiting for the partner's answer. */
export interface TradeOffer {
  player: string;
  partner: string;
  gives: TradeSide;
  gets: TradeSide;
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
  offer: TradeOffer | null;
  agentNotes: string;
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
  /** The game's start time, also its folder name in saves/. */
  gameId: string;
  state: GameState;
  log: LogEntry[];
  banter: BanterLine[];
  /** Static mode: the decision waiting for Agent, or null. */
  agentDecision: string | null;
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

/** Dynamic mode: Agent's reading of one phrase, applied as given. Summary is its speech. */
export interface StateUpdatedEvent extends GameEvent {
  type: 'state_updated';
  transcript: string;
  steps: Step[];
  changes: StateChange[];
  /** The summary ends with a question the table still has to answer. */
  awaitsAnswer: boolean;
  notes: string | null;
}

/** One line of the metrics log: a phrase (either mode), a Agent decision or an undo. */
export interface MetricRecord {
  at: string;
  kind: 'phrase' | 'decision' | 'undo';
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
  awaitsAnswer?: boolean;
  invariantProblems?: string | null;
  removed?: string;
  secondsAfter?: number;
}

/** The parser's reading of a phrase, checked against the state but not applied. */
export interface Proposal {
  /** In order; may include app-inferred events (source 'app'). */
  events: GameEvent[];
  readback: string;
  changes: EventChange[];
  problem: string | null;
}
