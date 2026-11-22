import { MAX_PLAYERS, MIN_PLAYERS } from './constants';
import type { NewGameAction, NewGameForm } from './types';

/** Moves Agent's index along when players are removed or reordered. */
export function newGameReducer(form: NewGameForm, action: NewGameAction): NewGameForm {
  const { players, agent } = form;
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
      const next = index < agent ? agent - 1 : index === agent ? 0 : agent;
      return { ...form, players: players.filter((_, i) => i !== index), agent: next };
    }
    case 'PLAYER_MOVED': {
      const from = action.index;
      const to = from + action.by;
      if (to < 0 || to >= players.length) return form;
      const moved = [...players];
      [moved[from], moved[to]] = [moved[to], moved[from]];
      const next = agent === from ? to : agent === to ? from : agent;
      return { ...form, players: moved, agent: next };
    }
    case 'AGENT_SET':
      return { ...form, agent: action.index };
    case 'RULE_SET':
      return { ...form, rules: { ...form.rules, [action.key]: action.value } };
  }
}
