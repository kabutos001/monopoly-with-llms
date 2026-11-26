import { type FC, useEffect } from 'react';

import type { BanterLine, Player } from '../../../types/game';
import type { TurnPages } from '../types';
import { useScrollToBottom } from '../useScrollToBottom';
import { groupBanterByTurn, scrollToTurn } from '../utils';
import BanterChapter from './BanterChapter';
import Panel from './Panel';
import TurnPager from './TurnPager';

interface BanterLogProperties {
  pages: TurnPages<BanterLine>;
  players: Player[];
}

const BanterLog: FC<BanterLogProperties> = ({ pages, players }) => {
  // On an older page, new lines must not yank the view to the bottom.
  const following = pages.page === pages.last;
  const bodyRef = useScrollToBottom<HTMLDivElement>(
    `${pages.page}:${following ? pages.items.length : 0}`
  );
  const { focus } = pages;

  useEffect(() => {
    if (focus && bodyRef.current) scrollToTurn(bodyRef.current, focus.turn);
  }, [focus, bodyRef]);

  return (
    <Panel title="Banter" bodyRef={bodyRef} footer={<TurnPager pages={pages} />}>
      <div className="flex flex-col gap-3 font-mono text-sm">
        {groupBanterByTurn(pages.items).map((chapter) => (
          <BanterChapter key={chapter.turn} chapter={chapter} players={players} />
        ))}
      </div>
    </Panel>
  );
};

export default BanterLog;
