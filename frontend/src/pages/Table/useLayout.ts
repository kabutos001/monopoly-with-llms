import { useEffect, useState } from 'react';

import { DEFAULT_LAYOUT, LAYOUT_KEY, MIN_PANE } from './constants';
import type { Layout } from './types';
import { clamp } from './utils';

function loadLayout(): Layout {
  try {
    return { ...DEFAULT_LAYOUT, ...JSON.parse(localStorage.getItem(LAYOUT_KEY) ?? '{}') };
  } catch {
    return DEFAULT_LAYOUT;
  }
}

/** Pane sizes for the table, remembered across reloads. Setters take the divider position in %. */
export function useLayout() {
  const [layout, setLayout] = useState(loadLayout);

  useEffect(() => {
    localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout));
  }, [layout]);

  return {
    layout,
    setLeft: (pct: number) =>
      setLayout((l) => ({ ...l, left: clamp(pct, MIN_PANE, 100 - l.right - MIN_PANE) })),
    setRight: (pct: number) =>
      setLayout((l) => ({ ...l, right: clamp(100 - pct, MIN_PANE, 100 - l.left - MIN_PANE) })),
    setTop: (pct: number) =>
      setLayout((l) => ({ ...l, top: clamp(pct, MIN_PANE, 100 - MIN_PANE) })),
  };
}
