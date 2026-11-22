import type { FC } from 'react';

import type { PropertyGroupData } from '../types';
import PropertySquareGroup from './PropertySquareGroup';

interface PropertySquaresProperties {
  groups: PropertyGroupData[];
}

/** The collapsed card's property row: one tile per square, colour groups split by a line. */
const PropertySquares: FC<PropertySquaresProperties> = ({ groups }) => (
  <div className="mt-1 flex flex-wrap gap-y-1 divide-x divide-stone-300">
    {groups.map((entry) => (
      <PropertySquareGroup key={entry.group} data={entry} />
    ))}
  </div>
);

export default PropertySquares;
