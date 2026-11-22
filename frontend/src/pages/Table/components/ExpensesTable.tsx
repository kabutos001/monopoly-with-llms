import type { FC } from 'react';

import type { Player } from '../../../types/game';
import ExpenseRow from './ExpenseRow';

interface ExpensesTableProperties {
  players: Player[];
}

/** What each player has paid the bank and the Free Parking pot so far. */
const ExpensesTable: FC<ExpensesTableProperties> = ({ players }) => (
  <table className="w-full font-mono text-sm tabular-nums">
    <thead className="text-xs text-stone-500">
      <tr>
        <th className="pr-2 text-left font-normal">Player</th>
        <th className="px-2 text-right font-normal">Bank</th>
        <th className="px-2 text-right font-normal">Pot</th>
        <th className="pl-2 text-right font-normal">Total</th>
      </tr>
    </thead>
    <tbody>
      {players.map((player, index) => (
        <ExpenseRow key={player.id} player={player} colorIndex={index} />
      ))}
    </tbody>
  </table>
);

export default ExpensesTable;
