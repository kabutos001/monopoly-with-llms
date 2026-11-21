import type { FC } from 'react';

import type { GameSnapshot } from '../../../types/game';
import type { GameActions, TableState } from '../types';
import { latestFableSpeech, latestFableUpdate } from '../utils';
import BanterToggle from './BanterToggle';
import FableReplyCard from './FableReplyCard';
import FableStatus from './FableStatus';
import ModeToggle from './ModeToggle';
import PhraseInput from './PhraseInput';
import PushToTalkButton from './PushToTalkButton';
import ReadbackCard from './ReadbackCard';
import ResetButton from './ResetButton';
import TurnHeader from './TurnHeader';
import UndoButton from './UndoButton';
import VoiceStatus from './VoiceStatus';

interface TurnConsoleProperties {
  game: GameSnapshot;
  table: TableState;
  actions: GameActions;
}

// Later: this console sits in the empty middle of an 11×11 board grid (see FRONTEND_PLAN.md).
const TurnConsole: FC<TurnConsoleProperties> = ({ game, table, actions }) => {
  const { state } = game;
  const busy = table.status !== 'idle';
  // Talking and typing stay open while busy: phrases queue up behind each other.
  const loading = table.status === 'loading';

  return (
    <section className="flex min-h-0 flex-col items-center gap-5 overflow-y-auto rounded-lg border border-stone-300 bg-white p-6 shadow-sm">
      <TurnHeader state={state} />
      {state.mode === 'dynamic' ? (
        <FableReplyCard entry={latestFableUpdate(game.log)} players={state.players} />
      ) : (
        <ReadbackCard
          proposal={table.proposal}
          players={state.players}
          disabled={busy}
          onConfirm={actions.confirm}
          onReject={actions.reject}
        />
      )}
      <PushToTalkButton
        talking={table.talking}
        disabled={loading}
        onStart={actions.startTalking}
        onStop={actions.stopTalking}
      />
      <VoiceStatus table={table} />
      <PhraseInput disabled={loading} onSubmit={actions.submitPhrase} />
      <FableStatus
        mode={state.mode}
        thinking={table.status === 'thinking'}
        decision={game.fableDecision}
        lastSpeech={latestFableSpeech(game.log)}
        disabled={busy}
        onAsk={actions.askFable}
      />
      <div className="mt-auto flex flex-wrap items-center justify-center gap-4">
        <ModeToggle mode={state.mode} disabled={busy} onSwitch={actions.switchMode} />
        <BanterToggle on={table.banterOn} onToggle={actions.toggleBanter} />
        <UndoButton lastEntry={game.log.at(-1)} disabled={busy} onUndo={actions.undoLast} />
        <ResetButton state={state} disabled={busy} onReset={actions.reset} />
      </div>
    </section>
  );
};

export default TurnConsole;
