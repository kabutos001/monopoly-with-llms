import type { FC } from 'react';

interface BanterToggleProperties {
  on: boolean;
  onToggle: () => void;
}

const BanterToggle: FC<BanterToggleProperties> = ({ on, onToggle }) => (
  <label className="flex cursor-pointer items-center gap-2 text-sm text-stone-700">
    <input type="checkbox" checked={on} onChange={onToggle} className="size-4" />
    Banter mic {on && <span className="size-2 animate-pulse rounded-full bg-red-600" />}
  </label>
);

export default BanterToggle;
