import type { FC } from 'react';

import type { Player } from '../../../types/game';
import { PLAYER_COLORS } from '../constants';
import { formatEuro } from '../utils';

interface ExpenseRowProperties {
  player: Player;
  colorIndex: number;
}

const ExpenseRow: FC<ExpenseRowProperties> = ({ player, colorIndex }) => (
  <tr className={`hover:bg-stone-100 ${player.bankrupt ? 'bg-stone-50' : ''}`}>
    <td className={`py-0.5 pr-2 ${PLAYER_COLORS[colorIndex % PLAYER_COLORS.length]}`}>
      {player.name}
    </td>
    <td className="px-2 text-right">{formatEuro(player.paidToBank)}</td>
    <td className="px-2 text-right">{formatEuro(player.paidToPot)}</td>
    <td className="pl-2 text-right font-semibold">
      {formatEuro(player.paidToBank + player.paidToPot)}
    </td>
  </tr>
);

export default ExpenseRow;
