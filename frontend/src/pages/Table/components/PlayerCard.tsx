import { type FC, useState } from 'react';

import type { Player, PropertyState } from '../../../types/game';
import { PLAYER_COLORS } from '../constants';
import { formatEuro, groupProperties, ordinal, placeLabel, squareName } from '../utils';
import PropertyGroup from './PropertyGroup';
import PropertySquares from './PropertySquares';

interface PlayerCardProperties {
  player: Player;
  colorIndex: number;
  properties: Record<string, PropertyState>;
  isCurrent: boolean;
}

/** Collapsed: name, cash and property tiles (bankrupt players: one line with their place). */
const PlayerCard: FC<PlayerCardProperties> = ({ player, colorIndex, properties, isCurrent }) => {
  const [collapsed, setCollapsed] = useState(player.bankrupt);
  const groups = groupProperties(properties, player.id);
  const color = PLAYER_COLORS[colorIndex % PLAYER_COLORS.length];
  const place = placeLabel(player.place);
  const out = collapsed && player.bankrupt && player.place !== null;
  const toggle = () => setCollapsed(!collapsed);
  // Collapsed, the whole card is the toggle; expanded, only the name row (edge to edge).
  const hover = player.bankrupt ? 'hover:bg-stone-200' : 'hover:bg-stone-100';

  return (
    <article
      onClick={collapsed ? toggle : undefined}
      className={`rounded-md border ${out ? 'px-3 py-1' : 'p-3'} ${isCurrent ? 'border-stone-900 ring-1 ring-stone-900' : 'border-stone-200'} ${player.bankrupt ? 'bg-stone-100' : ''} ${collapsed ? `cursor-pointer ${hover}` : ''}`}
    >
      <button
        type="button"
        aria-expanded={!collapsed}
        onClick={collapsed ? undefined : toggle}
        title={collapsed ? 'Show details' : 'Hide details'}
        className={`flex cursor-pointer items-baseline gap-2 text-left text-base font-semibold ${collapsed ? 'w-full' : `-mx-3 -mt-3 w-[calc(100%+1.5rem)] rounded-t-md px-3 pt-3 pb-2 ${hover}`}`}
      >
        <span className={`shrink-0 ${color}`}>
          <span className="mr-1 inline-block w-4 text-lg leading-none text-stone-400">
            {collapsed ? '▸' : '▾'}
          </span>
          {player.name}
          {player.isAgent && (
            <span className="ml-1.5 inline-grid h-[1.4em] min-w-[1.4em] place-items-center rounded-sm border-2 border-current px-0.5 align-middle leading-none">
              AI
            </span>
          )}
        </span>
        <span className="min-w-0 flex-1 truncate text-sm font-normal text-stone-500">
          {!out && squareName(player.position)}
        </span>
        {out && player.place !== null ? (
          <span>{ordinal(player.place)}</span>
        ) : (
          <span className={`tabular-nums ${player.cash < 0 ? 'text-red-700' : ''}`}>
            {formatEuro(player.cash)}
          </span>
        )}
      </button>
      {collapsed ? (
        !out && <PropertySquares groups={groups} />
      ) : (
        <div className="border-t border-stone-200 pt-2">
          {place && (
            <div className={player.place === 1 ? 'text-emerald-700' : 'text-red-700'}>{place}</div>
          )}
          {player.cash < 0 && <div className="text-red-700">in debt: must raise money</div>}
          {player.inJail && (
            <div className="text-red-700">in jail · failed rolls {player.jailTurns}/3</div>
          )}
          {player.jailCards > 0 && (
            <div className="text-stone-600">get-out-of-jail cards: {player.jailCards}</div>
          )}
          {groups.length === 0 ? (
            <div className="text-stone-400">no properties</div>
          ) : (
            <ul className="flex flex-col gap-1">
              {groups.map((entry) => (
                <PropertyGroup key={entry.group} data={entry} />
              ))}
            </ul>
          )}
        </div>
      )}
    </article>
  );
};

export default PlayerCard;
