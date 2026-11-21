import type { FC } from 'react';

import type { PropertyState } from '../../../types/game';
import { houseLabel, squareName } from '../utils';

interface PropertyItemProperties {
  square: number;
  property: PropertyState;
}

const PropertyItem: FC<PropertyItemProperties> = ({ square, property }) => (
  <span className={property.mortgaged ? 'text-stone-400 line-through' : ''}>
    {squareName(square)}
    {property.houses > 0 && <b className="ml-1">{houseLabel(property.houses)}</b>}
    {property.mortgaged && <span className="ml-1 no-underline">(mortgaged)</span>}
  </span>
);

export default PropertyItem;
