import type { FC } from 'react';

import type { PropertyGroupData } from '../types';
import PropertySquare from './PropertySquare';

interface PropertySquareGroupProperties {
  data: PropertyGroupData;
}

const PropertySquareGroup: FC<PropertySquareGroupProperties> = ({ data }) => (
  <span className="flex gap-0.5 px-1.5 first:pl-0">
    {data.properties.map(({ square, property }) => (
      <PropertySquare key={square} square={square} property={property} />
    ))}
  </span>
);

export default PropertySquareGroup;
