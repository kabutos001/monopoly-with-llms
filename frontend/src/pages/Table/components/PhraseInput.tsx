import { type FC, type FormEvent, useState } from 'react';

interface PhraseInputProperties {
  disabled: boolean;
  onSubmit: (phrase: string) => void;
}

const PhraseInput: FC<PhraseInputProperties> = ({ disabled, onSubmit }) => {
  const [phrase, setPhrase] = useState('');

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = phrase.trim();
    if (!trimmed || disabled) return;
    onSubmit(trimmed);
    setPhrase('');
  }

  return (
    <form onSubmit={handleSubmit} className="flex w-full max-w-xl gap-2">
      <input
        value={phrase}
        onChange={(event) => setPhrase(event.target.value)}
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
