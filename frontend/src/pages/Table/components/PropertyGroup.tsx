import type { FC } from 'react';

import { GROUP_SWATCH } from '../constants';
import type { PropertyGroupData } from '../types';
import PropertyItem from './PropertyItem';

interface PropertyGroupProperties {
  data: PropertyGroupData;
}

const PropertyGroup: FC<PropertyGroupProperties> = ({ data }) => (
  <li className="flex items-start gap-2">
    <span
      role="img"
      aria-label={data.group}
      title={data.group}
      className={`mt-1 size-3 shrink-0 rounded-sm ${GROUP_SWATCH[data.group]}`}
    />
    <span className="flex flex-wrap gap-x-3">
      {data.properties.map(({ square, property }) => (
        <PropertyItem key={square} square={square} property={property} />
      ))}
    </span>
  </li>
);

export default PropertyGroup;
