import type { FC, FormEvent } from 'react';

interface PhraseInputProperties {
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
  onSubmit: (phrase: string) => void;
}

const PhraseInput: FC<PhraseInputProperties> = ({ value, disabled, onChange, onSubmit }) => {
  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSubmit(trimmed);
    onChange('');
  }

  return (
    <form onSubmit={handleSubmit} className="flex w-full max-w-xl gap-2">
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="…or type a phrase, e.g. “Alice hat eine Sieben gewürfelt”"
        aria-label="Game input phrase"
        className="flex-1 rounded-md border border-stone-300 px-3 py-2 hover:border-stone-400 focus:border-stone-900 focus:outline-none"
      />
      <button
        type="submit"
        disabled={disabled}
        className="rounded-md bg-stone-900 px-4 py-2 font-semibold text-white hover:bg-stone-700 disabled:opacity-40"
      >
        Send
      </button>
    </form>
  );
};

export default PhraseInput;
