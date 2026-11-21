import type { FC } from 'react';

import { dragHandlers, pointerPercent } from '../utils';

interface JunctionHandleProperties {
  /** Height of the pane above the horizontal gutter, in %. */
  top: number;
  /** Called while dragging with x in % of the table and y in % of the column height. */
  onDrag: (x: number, y: number) => void;
}

/**
 * Free 2D handle where a vertical gutter meets a horizontal one. Render it inside the vertical
 * Divider: that divider spans the same height as the column it borders.
 */
const JunctionHandle: FC<JunctionHandleProperties> = ({ top, onDrag }) => {
  const handlers = dragHandlers((event) => {
    const divider = event.currentTarget.parentElement;
    const table = event.currentTarget.closest('main');
    if (divider && table) onDrag(pointerPercent(event, table).x, pointerPercent(event, divider).y);
  });

  return (
    <div
      {...handlers}
      className="absolute left-1/2 z-10 size-4 -translate-1/2 cursor-move touch-none rounded-full border-2 border-white bg-stone-400 shadow transition-colors hover:bg-stone-600 active:bg-stone-700"
      // Centre on the horizontal gutter (1rem tall) in the neighbouring column.
      style={{ top: `calc((100% - 1rem) * ${top / 100} + 0.5rem)` }}
    />
  );
};

export default JunctionHandle;
