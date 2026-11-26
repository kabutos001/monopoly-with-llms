import { useEffect, useReducer, useRef } from 'react';

import {
  addBanter,
  applyEvents,
  askAgent,
  getGame,
  proposeEvents,
  resetGame,
  switchMode,
  undoEvents,
  updateGame,
} from '../../api/game';
import { transcribe } from '../../api/voice';
import type { GameMode, GameSnapshot, NewGameSetup } from '../../types/game';
import { micError, speak, startRecording, stopSpeaking, unlockAudio } from './audio';
import { SPOKEN } from './constants';
import { INITIAL_TABLE_STATE, tableReducer } from './tableReducer';
import type { GameActions, MicState, Status, TableState } from './types';
import { useBanterMic } from './useBanterMic';
import { useMic } from './useMic';
import { describeEntry, isAgentReply, isStateUpdate, proposalSpeech, voiceCommand } from './utils';

const errorMessage = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** The table's game state from the backend, plus the voice flow for both modes. */
export function useGameState(): { table: TableState; mic: MicState; actions: GameActions } {
  const [table, dispatch] = useReducer(tableReducer, INITIAL_TABLE_STATE);
  const latest = useRef(table);
  const stopRecording = useRef<(() => void) | null>(null);
  const recording = useRef(false);
  const cancelled = useRef(false);
  const { mic, toggleMic } = useMic();
  // Phrases are handled one at a time, in the order they were spoken.
  const queue = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => {
    latest.current = table;
  });

  useEffect(() => {
    getGame()
      .then((game) => dispatch({ type: 'GAME_LOADED', game }))
      .catch((error) => dispatch({ type: 'ERROR_SET', error: errorMessage(error) }))
      .finally(() => dispatch({ type: 'STATUS_SET', status: 'idle' }));
  }, []);

  const banterActive = table.banterOn && mic === 'on' && !table.talking && table.status === 'idle';
  useBanterMic(banterActive, (audio) => {
    addBanter(audio)
      .then(({ lines }) => dispatch({ type: 'BANTER_ADDED', lines }))
      .catch((error) => console.warn('Banter transcription failed', error));
  });

  const setStatus = (status: Status) => dispatch({ type: 'STATUS_SET', status });

  async function say(text: string) {
    if (!text) return;
    setStatus('speaking');
    try {
      await speak(text);
    } catch (error) {
      console.warn('Speech failed', error); // the text is on screen anyway
    }
  }

  /** Queue one flow behind the others; errors land in the console panel and are announced. */
  function run(task: () => Promise<void>) {
    queue.current = queue.current.then(async () => {
      dispatch({ type: 'ERROR_SET', error: null });
      try {
        await task();
      } catch (error) {
        dispatch({ type: 'ERROR_SET', error: errorMessage(error) });
        await say(SPOKEN.failed);
      } finally {
        setStatus('idle');
      }
    });
  }

  /** Show a new game state; if a decision now waits for Agent, ask Agent next. */
  function loaded(game: GameSnapshot) {
    dispatch({ type: 'GAME_LOADED', game });
    if (game.agentDecision) run(letAgentDecide);
  }

  /** Static mode: Agent decides; its actions are applied and its speech is read aloud. */
  async function letAgentDecide() {
    setStatus('thinking');
    const game = await askAgent();
    loaded(game);
    const reply = game.entries.find((entry) => isAgentReply(entry.event));
    if (reply) await say(reply.event.summary);
  }

  async function confirm() {
    const proposal = latest.current.proposal;
    if (!proposal?.events.length || proposal.problem) return;
    setStatus('applying');
    const game = await applyEvents(proposal.events);
    loaded(game);
    dispatch({ type: 'PROPOSAL_SET', proposal: null });
    await say(SPOKEN.confirmed);
  }

  async function reject() {
    dispatch({ type: 'PROPOSAL_SET', proposal: null });
    await say(SPOKEN.rejected);
  }

  /** Undo rule: rewind to before an event. If Agent acted after it, Agent is asked again. */
  async function undo(eventId?: number) {
    setStatus('applying');
    const result = await undoEvents(eventId);
    dispatch({ type: 'PROPOSAL_SET', proposal: null });
    loaded(result);
    const removed = result.removed.map(describeEntry).join(', ');
    await say(`${SPOKEN.undone} ${removed}`);
  }

  const undoLast = () => undo();

  /** Start a new game; the backend archives the old one. */
  async function reset(setup: NewGameSetup) {
    setStatus('applying');
    loaded(await resetGame(setup));
    dispatch({ type: 'PROPOSAL_SET', proposal: null });
    dispatch({ type: 'TRANSCRIPT_SET', transcript: null });
  }

  async function changeMode(mode: GameMode) {
    setStatus('applying');
    loaded(await switchMode(mode));
    dispatch({ type: 'PROPOSAL_SET', proposal: null });
  }

  /** Static mode: the parser proposes, the table confirms. */
  async function propose(text: string) {
    const command = voiceCommand(text);
    if (command && command !== 'undo' && latest.current.proposal) {
      return command === 'confirm' ? confirm() : reject();
    }
    setStatus('parsing');
    const proposal = await proposeEvents(text);
    dispatch({ type: 'PROPOSAL_SET', proposal });
    await say(proposalSpeech(proposal, latest.current.game?.state.players ?? []));
  }

  /** Dynamic mode: Agent's update is applied straight away; undo is the safety net. */
  async function tellAgent(text: string) {
    setStatus('thinking');
    const game = await updateGame(text);
    dispatch({ type: 'GAME_LOADED', game });
    if (isStateUpdate(game.entry.event)) await say(game.entry.event.summary);
  }

  async function handlePhrase(text: string) {
    dispatch({ type: 'TRANSCRIPT_SET', transcript: text });
    if (voiceCommand(text) === 'undo') return undoLast();
    return latest.current.game?.state.mode === 'dynamic' ? tellAgent(text) : propose(text);
  }

  async function fillDraft(audio: Blob) {
    try {
      const text = await transcribe(audio);
      const draft = `${latest.current.draft} ${text}`.trim();
      dispatch({ type: 'DRAFT_SET', draft });
    } catch (error) {
      dispatch({ type: 'ERROR_SET', error: errorMessage(error) });
    }
  }

  function handleRecording(audio: Blob) {
    if (cancelled.current) return void fillDraft(audio);
    const text = transcribe(audio); // starts now, even while earlier phrases are queued
    text.catch(() => undefined); // handled when its turn comes
    run(async () => {
      setStatus('transcribing');
      const phrase = await text;
      if (!phrase) throw new Error("Didn't catch that, please try again");
      await handlePhrase(phrase);
    });
  }

  async function startTalking() {
    if (latest.current.status === 'loading') return;
    recording.current = true;
    cancelled.current = false;
    stopSpeaking();
    unlockAudio();
    dispatch({ type: 'TALKING_SET', talking: true });
    try {
      const stop = await startRecording(handleRecording);
      if (recording.current) stopRecording.current = stop;
      else stop(); // clicked again before the mic opened
    } catch (error) {
      recording.current = false;
      dispatch({ type: 'TALKING_SET', talking: false });
      dispatch({ type: 'ERROR_SET', error: micError(error) });
    }
  }

  function stopTalking() {
    recording.current = false;
    dispatch({ type: 'TALKING_SET', talking: false });
    stopRecording.current?.();
    stopRecording.current = null;
  }

  function toggleTalking() {
    if (recording.current) stopTalking();
    else void startTalking();
  }

  function cancelTalking() {
    if (!recording.current) return;
    cancelled.current = true;
    stopTalking();
  }

  return {
    table,
    mic,
    actions: {
      confirm: () => run(confirm),
      reject: () => run(reject),
      undoLast: () => run(undoLast),
      undoTo: (eventId) => run(() => undo(eventId)),
      askAgent: () => run(letAgentDecide),
      reset: (setup) => run(() => reset(setup)),
      submitPhrase: (text) => run(() => handlePhrase(text)),
      toggleTalking,
      cancelTalking,
      setDraft: (draft) => dispatch({ type: 'DRAFT_SET', draft }),
      toggleMic,
      toggleBanter: () => dispatch({ type: 'BANTER_TOGGLED' }),
      switchMode: (mode) => run(() => changeMode(mode)),
    },
  };
}
