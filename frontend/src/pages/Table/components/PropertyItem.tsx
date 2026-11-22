import type { FC } from 'react';

import type { PropertyState } from '../../../types/game';
import { houseLabel, squareName } from '../utils';
import PropertySquare from './PropertySquare';

interface PropertyItemProperties {
  square: number;
  property: PropertyState;
}

/** Swatch, name, and buildings right-aligned so they line up in a column. */
const PropertyItem: FC<PropertyItemProperties> = ({ square, property }) => (
  <li className="-mx-1 flex items-center gap-2 rounded px-1 hover:bg-stone-100">
    <PropertySquare square={square} property={property} />
    <span className={`flex-1 ${property.mortgaged ? 'text-stone-400 line-through' : ''}`}>
      {squareName(square)}
      {property.mortgaged && ' (mortgaged)'}
    </span>
    <b className="tabular-nums">{houseLabel(property.houses)}</b>
  </li>
);

export default PropertyItem;
