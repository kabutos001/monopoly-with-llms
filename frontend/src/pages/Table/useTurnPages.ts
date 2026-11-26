import { useState } from 'react';

import type { TurnPages } from './types';
import { turnPage } from './utils';

interface View {
  picked: number | null; // null follows the newest page
  focus: { turn: number } | null; // new object per jump, so jumping to the same turn re-scrolls
}

export function useTurnPages<T extends { turn: number }>(items: T[], size: number): TurnPages<T> {
  const [view, setView] = useState<View>({ picked: null, focus: null });
  const latestTurn = items.at(-1)?.turn ?? 1;
  const last = turnPage(latestTurn, size);
  const page = Math.min(view.picked ?? last, last); // an undo can remove the picked page
  const pick = (next: number) => (next >= last ? null : Math.max(next, 0));

  return {
    items: items.filter((item) => turnPage(item.turn, size) === page),
    page,
    last,
    fromTurn: page * size + 1,
    toTurn: Math.min((page + 1) * size, latestTurn),
    focus: view.focus,
    older: () => setView({ picked: pick(page - 1), focus: null }),
    newer: () => setView({ picked: pick(page + 1), focus: null }),
    show: (turn) => setView({ picked: pick(turnPage(turn, size)), focus: { turn } }),
  };
}
