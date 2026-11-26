import { type FC, useReducer, useRef } from 'react';

import type { GameState, NewGameSetup } from '../../../types/game';
import { MAX_PLAYERS, MIN_PLAYERS, RULE_LABEL } from '../constants';
import { newGameReducer } from '../newGameReducer';
import type { RuleKey } from '../types';
import { formFromState, setupFromForm, setupProblem } from '../utils';
import PlayerRow from './PlayerRow';
import RuleInput from './RuleInput';

interface ResetButtonProperties {
  gameId: string;
  state: GameState;
  disabled: boolean;
  onReset: (setup: NewGameSetup) => void;
}

/** "New game…": a dialog for players, turn order, the AI seat and house rules. */
const ResetButton: FC<ResetButtonProperties> = ({ gameId, state, disabled, onReset }) => {
  const dialog = useRef<HTMLDialogElement>(null);
  const [form, dispatch] = useReducer(newGameReducer, state, formFromState);
  const problem = setupProblem(form);

  const open = () => {
    dispatch({ type: 'FORM_LOADED', form: formFromState(state) });
    dialog.current?.showModal();
  };

  const start = () => {
    if (problem) return;
    dialog.current?.close();
    onReset(setupFromForm(form));
  };

  return (
    <>
      <button
        type="button"
        onClick={open}
        disabled={disabled}
        className="h-9 min-w-0 truncate rounded-md border border-stone-300 px-2 text-sm text-stone-600 hover:bg-stone-50 disabled:opacity-40"
      >
        New game…
      </button>
      <dialog
        ref={dialog}
        className="m-auto w-full max-w-lg rounded-lg p-6 text-stone-900 shadow-xl backdrop:bg-stone-900/40"
      >
        <form
          method="dialog"
          onSubmit={(event) => {
            event.preventDefault();
            start();
          }}
          className="flex flex-col gap-5"
        >
          <h2 className="text-xl font-semibold">New game</h2>
          <section className="flex flex-col gap-2">
            <h3 className="text-xs font-semibold tracking-widest text-stone-500 uppercase">
              Players in turn order
            </h3>
            <ol className="flex flex-col gap-2">
              {form.players.map((name, index) => (
                <PlayerRow
                  key={index}
                  index={index}
                  name={name}
                  isAgent={form.agent === index}
                  isFirst={index === 0}
                  isLast={index === form.players.length - 1}
                  canRemove={form.players.length > MIN_PLAYERS}
                  dispatch={dispatch}
                />
              ))}
            </ol>
            <button
              type="button"
              onClick={() => dispatch({ type: 'PLAYER_ADDED' })}
              disabled={form.players.length >= MAX_PLAYERS}
              className="self-start text-sm text-sky-700 hover:underline disabled:opacity-40"
            >
              + Add player
            </button>
          </section>
          <section className="flex flex-col gap-2 text-sm">
            <h3 className="text-xs font-semibold tracking-widest text-stone-500 uppercase">
              House rules
            </h3>
            {Object.entries(RULE_LABEL).map(([key, label]) => (
              <RuleInput
                key={key}
                ruleKey={key as RuleKey}
                label={label}
                value={form.rules[key as RuleKey]}
                dispatch={dispatch}
              />
            ))}
          </section>
          <p className="text-sm text-stone-500">
            The current game stays in saves/{gameId}/, nothing is deleted.
          </p>
          {problem && <p className="text-sm text-red-700">{problem}</p>}
          <div className="flex justify-end gap-3">
            <button
              type="button"
              onClick={() => dialog.current?.close()}
              className="rounded-md border border-stone-300 px-4 py-2 text-sm hover:bg-stone-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={Boolean(problem)}
              className="rounded-md bg-stone-900 px-4 py-2 text-sm text-white hover:bg-stone-700 disabled:opacity-40"
            >
              Start game
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
};

export default ResetButton;
