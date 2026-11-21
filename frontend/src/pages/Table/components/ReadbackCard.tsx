import type { FC } from 'react';

import type { Player, Proposal } from '../../../types/game';
import { formatChanges } from '../utils';

interface ReadbackCardProperties {
  proposal: Proposal | null;
  players: Player[];
  disabled: boolean;
  onConfirm: () => void;
  onReject: () => void;
}

const ReadbackCard: FC<ReadbackCardProperties> = ({
  proposal,
  players,
  disabled,
  onConfirm,
  onReject,
}) => {
  if (!proposal) {
    return (
      <div className="w-full max-w-xl rounded-lg border border-dashed border-stone-300 p-5 text-center text-stone-400">
        Nothing waiting for confirmation
      </div>
    );
  }

  const canConfirm = proposal.events.length > 0 && !proposal.problem;
  const types = proposal.events.map((event) => event.type.replaceAll('_', ' ')).join(', ');

  return (
    <div
      className={`w-full max-w-xl rounded-lg border-2 p-5 ${canConfirm ? 'border-amber-400 bg-amber-50' : 'border-red-300 bg-red-50'}`}
    >
      <div className="text-xs font-semibold tracking-widest text-amber-800 uppercase">
        Readback{types && ` · ${types}`}
      </div>
      {proposal.readback && <p className="mt-3 text-xl">“{proposal.readback}”</p>}
      {proposal.changes.length > 0 && (
        <p className="mt-2 font-mono text-sm text-stone-600">
          {formatChanges(proposal.changes, players)}
        </p>
      )}
      {proposal.problem && <p className="mt-3 text-red-700">{proposal.problem}</p>}
      <div className="mt-4 flex gap-3">
        <button
          type="button"
          onClick={onConfirm}
          disabled={disabled || !canConfirm}
          className="flex-1 rounded-md bg-green-700 py-3 text-lg font-semibold text-white hover:bg-green-800 disabled:opacity-40"
        >
          Confirm
        </button>
        <button
          type="button"
          onClick={onReject}
          disabled={disabled}
          className="flex-1 rounded-md border border-stone-400 bg-white py-3 text-lg font-semibold text-stone-700 hover:bg-stone-100 disabled:opacity-40"
        >
          Reject
        </button>
      </div>
    </div>
  );
};

export default ReadbackCard;
