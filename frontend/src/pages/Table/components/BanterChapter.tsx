import type { FC } from 'react';

import type { Player } from '../../../types/game';
import type { BanterChapter as BanterChapterData } from '../types';
import BanterLineItem from './BanterLine';

interface BanterChapterProperties {
  chapter: BanterChapterData;
  players: Player[];
}

const BanterChapter: FC<BanterChapterProperties> = ({ chapter, players }) => (
  <section data-turn={chapter.turn}>
    <h3 className="text-stone-400">── turn {chapter.turn} ──</h3>
    <ul>
      {chapter.lines.map((line) => (
        <BanterLineItem key={line.id} line={line} players={players} />
      ))}
    </ul>
  </section>
);

export default BanterChapter;
