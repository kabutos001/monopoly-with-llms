import type { Dispatch, FC } from 'react';

import type { NewGameAction, RuleKey } from '../types';

interface RuleInputProperties {
  ruleKey: RuleKey;
  label: string;
  value: number | boolean;
  dispatch: Dispatch<NewGameAction>;
}

/** A checkbox for on/off rules, a number field for amounts. */
const RuleInput: FC<RuleInputProperties> = ({ ruleKey, label, value, dispatch }) =>
  typeof value === 'boolean' ? (
    <label className="flex cursor-pointer items-center gap-2">
      <input
        type="checkbox"
        checked={value}
        onChange={(event) =>
          dispatch({ type: 'RULE_SET', key: ruleKey, value: event.target.checked })
        }
      />
      {label}
    </label>
  ) : (
    <label className="flex items-center justify-between gap-2">
      {label}
      <input
        type="number"
        min={ruleKey === 'maxJailTurns' ? 1 : 0}
        value={value}
        onChange={(event) =>
          dispatch({ type: 'RULE_SET', key: ruleKey, value: event.target.valueAsNumber || 0 })
        }
        className="w-24 rounded-md border border-stone-300 px-2 py-1 text-right font-mono hover:border-stone-400"
      />
    </label>
  );

export default RuleInput;
