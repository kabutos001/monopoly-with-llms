import type { FC, KeyboardEvent } from 'react';

interface PushToTalkButtonProperties {
  talking: boolean;
  disabled: boolean;
  onStart: () => void;
  onStop: () => void;
}

const PushToTalkButton: FC<PushToTalkButtonProperties> = ({
  talking,
  disabled,
  onStart,
  onStop,
}) => {
  function handleKeyDown(event: KeyboardEvent) {
    if (event.key !== ' ' || event.repeat) return;
    event.preventDefault();
    onStart();
  }

  function handleKeyUp(event: KeyboardEvent) {
    if (event.key === ' ') onStop();
  }

  return (
    <button
      type="button"
      aria-pressed={talking}
      disabled={disabled}
      onPointerDown={onStart}
      onPointerUp={onStop}
      onPointerLeave={onStop}
      onPointerCancel={onStop}
      onKeyDown={handleKeyDown}
      onKeyUp={handleKeyUp}
      onBlur={onStop}
      className={`size-44 shrink-0 touch-none rounded-full text-xl font-bold tracking-wide shadow-lg transition select-none disabled:opacity-40 ${
        talking ? 'scale-95 bg-red-600 text-white' : 'bg-stone-900 text-white hover:bg-stone-700'
      }`}
    >
      {talking ? 'LISTENING…' : 'HOLD TO SPEAK'}
    </button>
  );
};

export default PushToTalkButton;
