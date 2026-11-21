import type { FC } from 'react';

import type { Player, PropertyState } from '../../../types/game';
import { PLAYER_COLORS } from '../constants';
import { formatEuro, groupProperties, squareName } from '../utils';
import PropertyGroup from './PropertyGroup';

interface PlayerCardProperties {
  player: Player;
  colorIndex: number;
  properties: Record<string, PropertyState>;
  isCurrent: boolean;
}

const PlayerCard: FC<PlayerCardProperties> = ({ player, colorIndex, properties, isCurrent }) => {
  const groups = groupProperties(properties, player.id);
  const color = PLAYER_COLORS[colorIndex % PLAYER_COLORS.length];

  return (
    <article
      className={`rounded-md border p-3 ${isCurrent ? 'border-stone-900 ring-1 ring-stone-900' : 'border-stone-200'} ${player.bankrupt ? 'opacity-50' : ''}`}
    >
      <div className="flex items-baseline justify-between text-base font-semibold">
        <span className={color}>
          {isCurrent && '▶ '}
          {player.name}
          {player.isFable && <span className="ml-1 text-xs text-stone-400">AI</span>}
        </span>
        <span className={`tabular-nums ${player.cash < 0 ? 'text-red-700' : ''}`}>
          {formatEuro(player.cash)}
        </span>
      </div>
      <div className="text-stone-600">
        @ {squareName(player.position)} ({player.position})
      </div>
      {player.bankrupt && <div className="text-red-700">bankrupt</div>}
      {player.cash < 0 && <div className="text-red-700">in debt: must raise money</div>}
      {player.inJail && (
        <div className="text-red-700">in jail · failed rolls {player.jailTurns}/3</div>
      )}
      {player.jailCards > 0 && (
        <div className="text-stone-600">get-out-of-jail cards: {player.jailCards}</div>
      )}
      {groups.length === 0 ? (
        <div className="mt-2 text-stone-400">no properties</div>
      ) : (
        <ul className="mt-2 flex flex-col gap-1">
          {groups.map((entry) => (
            <PropertyGroup key={entry.group} data={entry} />
          ))}
        </ul>
      )}
    </article>
  );
};

export default PlayerCard;
