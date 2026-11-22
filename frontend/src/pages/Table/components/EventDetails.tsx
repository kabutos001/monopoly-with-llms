import type { FC } from 'react';

import type { LogEntry, Player } from '../../../types/game';
import { formatChanges, isStateUpdate } from '../utils';
import DetailSection from './DetailSection';
import StepList from './StepList';

interface EventDetailsProperties {
  entry: LogEntry;
  players: Player[];
}

/** What's behind an event-log line: the phrase, Agent's steps and the state changes. */
const EventDetails: FC<EventDetailsProperties> = ({ entry, players }) => {
  const { event, changes } = entry;

  return (
    <div className="pb-1 pl-8 text-stone-600">
      {isStateUpdate(event) && (
        <DetailSection title="Phrase">
          <div className="text-stone-500">«{event.transcript}»</div>
        </DetailSection>
      )}
      {isStateUpdate(event) && event.steps.length > 0 && (
        <DetailSection title={`Steps (${event.steps.length})`}>
          <StepList steps={event.steps} />
        </DetailSection>
      )}
      {changes.length > 0 && (
        <DetailSection title={`Changes (${changes.length})`}>
          <div className="text-stone-500">{formatChanges(changes, players)}</div>
        </DetailSection>
      )}
    </div>
  );
};

export default EventDetails;
