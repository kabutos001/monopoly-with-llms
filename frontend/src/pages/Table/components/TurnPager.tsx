import type { FC, ReactNode } from 'react';

import { PAGER_BUTTON } from '../constants';
import type { TurnPageControls } from '../types';

interface TurnPagerProperties {
  pages: TurnPageControls;
  children?: ReactNode;
}

const TurnPager: FC<TurnPagerProperties> = ({ pages, children }) => (
  <nav className="grid grid-cols-[auto_1fr_auto_auto] items-center font-mono text-xs text-stone-500">
    <button
      type="button"
      onClick={pages.older}
      disabled={pages.page === 0}
      className={PAGER_BUTTON}
    >
      ‹ older
    </button>
    <span className="truncate text-center tabular-nums">
      turns {pages.fromTurn}–{pages.toTurn} · page {pages.page + 1}/{pages.last + 1}
    </span>
    <button
      type="button"
      onClick={pages.newer}
      disabled={pages.page === pages.last}
      className={PAGER_BUTTON}
    >
      newer ›
    </button>
    {children && <div className="border-l border-stone-200">{children}</div>}
  </nav>
);

export default TurnPager;
