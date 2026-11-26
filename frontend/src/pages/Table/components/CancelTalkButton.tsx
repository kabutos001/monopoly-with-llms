import type { FC } from 'react';

interface CancelTalkButtonProperties {
  talking: boolean;
  onCancel: () => void;
}

const CancelTalkButton: FC<CancelTalkButtonProperties> = ({ talking, onCancel }) => (
  <button
    type="button"
    onClick={onCancel}
    title="Stop without sending; the words go into the text field to edit"
    className={`flex flex-col items-center rounded-md px-2 py-1 text-stone-600 hover:bg-stone-100 hover:text-stone-900 ${talking ? '' : 'invisible'}`}
  >
    <span className="text-sm">✕ cancel</span>
    <span className="text-xs text-stone-400">edit as text</span>
  </button>
);

export default CancelTalkButton;
