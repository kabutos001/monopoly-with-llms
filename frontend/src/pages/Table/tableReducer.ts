import type { TableAction, TableState } from './types';

export const INITIAL_TABLE_STATE: TableState = {
  game: null,
  proposal: null,
  transcript: null,
  status: 'loading',
  talking: false,
  error: null,
  banterOn: false,
  draft: '',
};

export function tableReducer(state: TableState, action: TableAction): TableState {
  switch (action.type) {
    case 'GAME_LOADED':
      return { ...state, game: action.game };
    case 'BANTER_ADDED':
      if (!state.game) return state;
      return { ...state, game: { ...state.game, banter: [...state.game.banter, ...action.lines] } };
    case 'PROPOSAL_SET':
      return { ...state, proposal: action.proposal };
    case 'TRANSCRIPT_SET':
      return { ...state, transcript: action.transcript };
    case 'STATUS_SET':
      return { ...state, status: action.status };
    case 'TALKING_SET':
      return { ...state, talking: action.talking };
    case 'ERROR_SET':
      return { ...state, error: action.error };
    case 'BANTER_TOGGLED':
      return { ...state, banterOn: !state.banterOn };
    case 'DRAFT_SET':
      return { ...state, draft: action.draft };
  }
}
