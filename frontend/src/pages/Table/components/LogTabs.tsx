import type { FC } from 'react';

import { LOG_TABS } from '../constants';
import type { LogTab } from '../types';

interface LogTabsProperties {
  tab: LogTab;
  onChange: (tab: LogTab) => void;
}

const TABS = Object.keys(LOG_TABS) as LogTab[];

const LogTabs: FC<LogTabsProperties> = ({ tab, onChange }) => (
  <span className="flex gap-4">
    {TABS.map((option) => (
      <button
        key={option}
        type="button"
        aria-pressed={option === tab}
        onClick={() => onChange(option)}
        className={`tracking-widest uppercase ${option === tab ? 'text-stone-900' : 'text-stone-400 hover:text-stone-600'}`}
      >
        {LOG_TABS[option]}
      </button>
    ))}
  </span>
);

export default LogTabs;
