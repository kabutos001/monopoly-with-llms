import type {
  BanterLine,
  ColorGroup,
  GameMode,
  GameSnapshot,
  HouseRules,
  NewGameSetup,
  PropertyState,
  Proposal,
} from '../../types/game';

export interface GameActions {
  confirm: () => void;
  reject: () => void;
  undoLast: () => void;
  undoTo: (eventId: number) => void;
  askAgent: () => void;
  reset: (setup: NewGameSetup) => void;
  toggleTalking: () => void;
  cancelTalking: () => void;
  setDraft: (draft: string) => void;
  toggleMic: () => void;
  submitPhrase: (phrase: string) => void;
  toggleBanter: () => void;
  switchMode: (mode: GameMode) => void;
}

/** What the table console is busy with. Anything but idle pauses the banter mic. */
export type Status =
  | 'loading'
  | 'idle'
  | 'transcribing'
  | 'parsing'
  | 'thinking'
  | 'applying'
  | 'speaking';

export interface TableState {
  game: GameSnapshot | null;
  proposal: Proposal | null;
  transcript: string | null;
  status: Status;
  /** The mic is recording. Separate from status: you may talk over a readback. */
  talking: boolean;
  draft: string;
  error: string | null;
  banterOn: boolean;
}

export type TableAction =
  | { type: 'GAME_LOADED'; game: GameSnapshot }
  | { type: 'BANTER_ADDED'; lines: BanterLine[] }
  | { type: 'PROPOSAL_SET'; proposal: Proposal | null }
  | { type: 'TRANSCRIPT_SET'; transcript: string | null }
  | { type: 'STATUS_SET'; status: Status }
  | { type: 'TALKING_SET'; talking: boolean }
  | { type: 'ERROR_SET'; error: string | null }
  | { type: 'BANTER_TOGGLED' }
  | { type: 'DRAFT_SET'; draft: string };

export interface OwnedProperty {
  square: number;
  property: PropertyState;
}

export interface PropertyGroupData {
  group: ColorGroup;
  properties: OwnedProperty[];
}

export interface BanterChapter {
  turn: number;
  lines: BanterLine[];
}

export type VoiceCommand = 'confirm' | 'reject' | 'undo';

export type LogTab = 'events' | 'metrics' | 'expenses';

export type Axis = 'x' | 'y';

/** The new-game dialog's form. `agent` is the index of the AI player. */
export interface NewGameForm {
  players: string[];
  agent: number;
  rules: HouseRules;
}

export type RuleKey = keyof HouseRules;

export type NewGameAction =
  | { type: 'FORM_LOADED'; form: NewGameForm }
  | { type: 'NAME_SET'; index: number; name: string }
  | { type: 'PLAYER_ADDED' }
  | { type: 'PLAYER_REMOVED'; index: number }
  | { type: 'PLAYER_MOVED'; index: number; by: -1 | 1 }
  | { type: 'AGENT_SET'; index: number }
  | { type: 'RULE_SET'; key: RuleKey; value: number | boolean };

/** Pane sizes in percent: left and right column widths, event log height in the right column. */
export interface Layout {
  left: number;
  right: number;
  top: number;
}

export interface TurnPageControls {
  page: number;
  last: number;
  fromTurn: number;
  toTurn: number;
  older: () => void;
  newer: () => void;
}

export interface TurnPages<T> extends TurnPageControls {
  items: T[];
  focus: { turn: number } | null;
  show: (turn: number) => void;
}

export type MicState = 'off' | 'opening' | 'on' | 'denied';
