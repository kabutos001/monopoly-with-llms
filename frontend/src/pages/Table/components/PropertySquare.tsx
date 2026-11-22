import type { FC } from 'react';

import type { PropertyState } from '../../../types/game';
import { BOARD } from '../board';
import { GROUP_SWATCH } from '../constants';
import { squareName, tileLetter } from '../utils';

interface PropertySquareProperties {
  square: number;
  property: PropertyState;
}

/** One owned square as a coloured tile: stations and utilities show their letter, mortgages are struck. */
const PropertySquare: FC<PropertySquareProperties> = ({ square, property }) => {
  const group = BOARD[square]?.group;
  const label = `${squareName(square)}${property.mortgaged ? ' (mortgaged)' : ''}`;

  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={`relative grid size-4 place-items-center overflow-hidden rounded-sm text-[10px] leading-none font-bold text-white ${group ? GROUP_SWATCH[group] : 'bg-stone-300'}`}
    >
      {tileLetter(square)}
      {property.mortgaged && (
        <span className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-stone-950" />
      )}
    </span>
  );
};

export default PropertySquare;
