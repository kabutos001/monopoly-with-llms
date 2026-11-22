import type { FC } from 'react';

import type { BanterLine as BanterLineData, Player } from '../../../types/game';
import { playerColor } from '../utils';

interface BanterLineProperties {
  line: BanterLineData;
  players: Player[];
}

const BanterLine: FC<BanterLineProperties> = ({ line, players }) => (
  <li className="-mx-1 rounded px-1 hover:bg-stone-100">
    <span className={`font-semibold ${playerColor(line.speaker, players)}`}>{line.speaker}:</span>{' '}
    {line.text}
  </li>
);

export default BanterLine;
