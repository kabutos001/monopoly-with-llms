import { MAX_PLAYERS, MIN_PLAYERS } from './constants';
import type { NewGameAction, NewGameForm } from './types';

/** Moves Fable's index along when players are removed or reordered. */
export function newGameReducer(form: NewGameForm, action: NewGameAction): NewGameForm {
  const { players, fable } = form;
  switch (action.type) {
    case 'FORM_LOADED':
      return action.form;
    case 'NAME_SET':
      return { ...form, players: players.map((n, i) => (i === action.index ? action.name : n)) };
    case 'PLAYER_ADDED':
      if (players.length >= MAX_PLAYERS) return form;
      return { ...form, players: [...players, ''] };
    case 'PLAYER_REMOVED': {
      if (players.length <= MIN_PLAYERS) return form;
      const { index } = action;
      const next = index < fable ? fable - 1 : index === fable ? 0 : fable;
      return { ...form, players: players.filter((_, i) => i !== index), fable: next };
    }
    case 'PLAYER_MOVED': {
      const from = action.index;
      const to = from + action.by;
      if (to < 0 || to >= players.length) return form;
      const moved = [...players];
      [moved[from], moved[to]] = [moved[to], moved[from]];
      const next = fable === from ? to : fable === to ? from : fable;
      return { ...form, players: moved, fable: next };
    }
    case 'FABLE_SET':
      return { ...form, fable: action.index };
    case 'RULE_SET':
      return { ...form, rules: { ...form.rules, [action.key]: action.value } };
  }
}
