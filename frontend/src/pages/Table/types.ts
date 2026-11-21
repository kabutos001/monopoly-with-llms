import type {
  BanterLine,
  ColorGroup,
  GameMode,
  GameSnapshot,
  PropertyState,
  Proposal,
} from '../../types/game';

export interface GameActions {
  confirm: () => void;
  reject: () => void;
  undoLast: () => void;
  startTalking: () => void;
  stopTalking: () => void;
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
  /** Push-to-talk is held. Separate from status: you may talk over a readback. */
  talking: boolean;
  error: string | null;
  banterOn: boolean;
}

export type TableAction =
  | { type: 'GAME_LOADED'; game: GameSnapshot }
  | { type: 'BANTER_ADDED'; lines: BanterLine[] }
  | { type: 'PROPOSAL_SET'; proposal: Proposal | null }
  | { type: 'TRANSCRIPT_SET'; transcript: string }
  | { type: 'STATUS_SET'; status: Status }
  | { type: 'TALKING_SET'; talking: boolean }
  | { type: 'ERROR_SET'; error: string | null }
  | { type: 'BANTER_TOGGLED' };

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

export type LogTab = 'events' | 'metrics';
