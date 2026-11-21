import type { FC } from 'react';

import type { GameState } from '../../../types/game';
import { PHASE_LABEL } from '../constants';
import { describeWaiting, playerName } from '../utils';

interface TurnHeaderProperties {
  state: GameState;
}

const TurnHeader: FC<TurnHeaderProperties> = ({ state }) => {
  const waiting = describeWaiting(state);

  return (
    <header className="text-center">
      <h1 className="text-2xl font-semibold">
        Turn {state.turn} · {playerName(state.currentPlayer, state.players)} ·{' '}
        <span className="font-mono text-xl text-stone-500">{PHASE_LABEL[state.phase]}</span>
      </h1>
      {waiting.length > 0 && (
        <p className="mt-1 text-sm text-amber-700">Waiting for: {waiting.join(' · ')}</p>
      )}
    </header>
  );
};

export default TurnHeader;
