import type { FC } from 'react';

interface BanterToggleProperties {
  on: boolean;
  disabled: boolean;
  onToggle: () => void;
}

// The dot is hidden, not removed, so toggling doesn't shift the label.
const BanterToggle: FC<BanterToggleProperties> = ({ on, disabled, onToggle }) => (
  <label className="flex h-9 cursor-pointer items-center justify-center gap-2 rounded-md border border-stone-300 text-sm text-stone-700 hover:bg-stone-50 has-disabled:cursor-default has-disabled:opacity-40">
    <input
      type="checkbox"
      checked={on && !disabled}
      disabled={disabled}
      onChange={onToggle}
      className="size-4"
    />
    Banter mic
    <span className={`size-2 animate-pulse rounded-full bg-red-600 ${on ? '' : 'invisible'}`} />
  </label>
);

export default BanterToggle;
