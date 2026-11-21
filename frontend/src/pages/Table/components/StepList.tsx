import type { FC } from 'react';

import type { Step } from '../../../types/game';

interface StepListProperties {
  steps: Step[];
}

/** Fable's worked-out steps; inferred ones are dimmed and marked. */
const StepList: FC<StepListProperties> = ({ steps }) => (
  <ol className="flex flex-col gap-0.5">
    {steps.map((step, index) => (
      <li key={index} className={step.kind === 'inferred' ? 'text-stone-500 italic' : ''}>
        {step.kind === 'inferred' ? '↳ ' : '• '}
        {step.text}
      </li>
    ))}
  </ol>
);

export default StepList;
