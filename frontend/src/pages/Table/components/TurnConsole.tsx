import type { FC } from 'react';

import type { GameSnapshot } from '../../../types/game';
import type { GameActions, MicState, TableState } from '../types';
import { latestAgentSpeech, latestAgentUpdate } from '../utils';
import AgentReplyCard from './AgentReplyCard';
import AgentStatus from './AgentStatus';
import BanterToggle from './BanterToggle';
import CancelTalkButton from './CancelTalkButton';
import MicSwitch from './MicSwitch';
import ModeToggle from './ModeToggle';
import PhraseInput from './PhraseInput';
import ReadbackCard from './ReadbackCard';
import ResetButton from './ResetButton';
import TalkButton from './TalkButton';
import TurnHeader from './TurnHeader';
import UndoButton from './UndoButton';
import VoiceStatus from './VoiceStatus';

interface TurnConsoleProperties {
  game: GameSnapshot;
  table: TableState;
  mic: MicState;
  actions: GameActions;
}

// Later: this console sits in the empty middle of an 11×11 board grid (see FRONTEND_PLAN.md).
const TurnConsole: FC<TurnConsoleProperties> = ({ game, table, mic, actions }) => {
  const { state } = game;
  const busy = table.status !== 'idle';
  // Talking and typing stay open while busy: phrases queue up behind each other.
  const loading = table.status === 'loading';
  const micReady = mic === 'on';

  return (
    <section className="flex min-h-0 flex-col items-center gap-5 overflow-y-auto rounded-lg border border-stone-300 bg-white p-6 shadow-sm">
      <TurnHeader state={state} />
      {state.mode === 'dynamic' ? (
        <AgentReplyCard entry={latestAgentUpdate(game.log)} />
      ) : (
        <ReadbackCard
          proposal={table.proposal}
          players={state.players}
          disabled={busy}
          onConfirm={actions.confirm}
          onReject={actions.reject}
        />
      )}
      <div className="grid w-full shrink-0 grid-cols-[1fr_auto_1fr] items-center gap-6">
        <div className="justify-self-end">
          <CancelTalkButton talking={table.talking} onCancel={actions.cancelTalking} />
        </div>
        <TalkButton
          talking={table.talking}
          disabled={loading || !micReady}
          onToggle={actions.toggleTalking}
        />
        <div className="justify-self-start">
          <MicSwitch mic={mic} disabled={table.talking} onToggle={actions.toggleMic} />
        </div>
      </div>
      <VoiceStatus table={table} />
      <PhraseInput
        value={table.draft}
        disabled={loading}
        onChange={actions.setDraft}
        onSubmit={actions.submitPhrase}
      />
      <AgentStatus
        mode={state.mode}
        thinking={table.status === 'thinking'}
        decision={game.agentDecision}
        lastSpeech={latestAgentSpeech(game.log)}
        disabled={busy}
        onAsk={actions.askAgent}
      />
      {/* Fixed grid, not flex-wrap: controls must not jump when a column is resized. */}
      <div className="mt-auto grid w-full max-w-xl grid-cols-2 items-start gap-3">
        <ModeToggle mode={state.mode} disabled={busy} onSwitch={actions.switchMode} />
        <BanterToggle on={table.banterOn} disabled={!micReady} onToggle={actions.toggleBanter} />
        <UndoButton lastEntry={game.log.at(-1)} disabled={busy} onUndo={actions.undoLast} />
        <ResetButton gameId={game.gameId} state={state} disabled={busy} onReset={actions.reset} />
      </div>
    </section>
  );
};

export default TurnConsole;
