import type { FC } from 'react';

import type { PropertyGroupData } from '../types';
import PropertyItem from './PropertyItem';

interface PropertyGroupProperties {
  data: PropertyGroupData;
}

/** One colour group: a line per property. */
const PropertyGroup: FC<PropertyGroupProperties> = ({ data }) => (
  <li>
    <ul>
      {data.properties.map(({ square, property }) => (
        <PropertyItem key={square} square={square} property={property} />
      ))}
    </ul>
  </li>
);

export default PropertyGroup;
