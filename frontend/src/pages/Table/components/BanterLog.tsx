import type { FC } from 'react';

import type { BanterLine, Player } from '../../../types/game';
import { useScrollToBottom } from '../useScrollToBottom';
import { groupBanterByTurn } from '../utils';
import BanterChapter from './BanterChapter';
import Panel from './Panel';

interface BanterLogProperties {
  banter: BanterLine[];
  players: Player[];
}

const BanterLog: FC<BanterLogProperties> = ({ banter, players }) => {
  const bodyRef = useScrollToBottom<HTMLDivElement>(banter.length);

  return (
    <Panel title="Banter" bodyRef={bodyRef}>
      <div className="flex flex-col gap-3 font-mono text-sm">
        {groupBanterByTurn(banter).map((chapter) => (
          <BanterChapter key={chapter.turn} chapter={chapter} players={players} />
        ))}
      </div>
    </Panel>
  );
};

export default BanterLog;
