import type { FC } from 'react';

import type { GameState } from '../../../types/game';
import BankSummary from './BankSummary';
import Panel from './Panel';
import PlayerCard from './PlayerCard';

interface PlayersPanelProperties {
  state: GameState;
}

const PlayersPanel: FC<PlayersPanelProperties> = ({ state }) => (
  <Panel title="Players">
    <div className="flex flex-col gap-3 font-mono text-sm">
      {state.players.map((player, index) => (
        <PlayerCard
          key={player.id}
          player={player}
          colorIndex={index}
          properties={state.properties}
          isCurrent={player.id === state.currentPlayer}
        />
      ))}
      <BankSummary bank={state.bank} rules={state.rules} />
    </div>
  </Panel>
);

export default PlayersPanel;
