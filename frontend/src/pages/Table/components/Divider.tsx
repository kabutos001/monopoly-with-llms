import type { FC, ReactNode } from 'react';

import { DIVIDER_CLASS, GRIP_CLASS } from '../constants';
import type { Axis } from '../types';
import { dragHandlers, pointerPercent } from '../utils';

interface DividerProperties {
  axis: Axis;
  /** Called while dragging with the pointer position in % of the parent grid. */
  onDrag: (pct: number) => void;
  children?: ReactNode;
}

/** Draggable gutter between two grid panes; `x` resizes columns, `y` resizes rows. */
const Divider: FC<DividerProperties> = ({ axis, onDrag, children }) => {
  const handlers = dragHandlers((event) => {
    const parent = event.currentTarget.parentElement;
    if (parent) onDrag(pointerPercent(event, parent)[axis]);
  });

  return (
    <div
      role="separator"
      aria-orientation={axis === 'x' ? 'vertical' : 'horizontal'}
      {...handlers}
      className={`group relative flex touch-none items-center justify-center ${DIVIDER_CLASS[axis]}`}
    >
      <div
        className={`rounded-full bg-stone-300 transition-colors group-hover:bg-stone-500 group-active:bg-stone-600 ${GRIP_CLASS[axis]}`}
      />
      {children}
    </div>
  );
};

export default Divider;
