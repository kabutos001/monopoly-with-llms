import type { PointerEvent } from 'react';

import type {
  BanterLine,
  EventChange,
  GameEvent,
  GameState,
  LogEntry,
  MetricRecord,
  NewGameSetup,
  Player,
  PropertyState,
  Proposal,
  StateUpdatedEvent,
  TradeSide,
} from '../../types/game';
import { BOARD } from './board';
import { GROUP_ORDER, PLAYER_COLORS, SPOKEN, VOICE_COMMANDS } from './constants';
import type { BanterChapter, NewGameForm, PropertyGroupData, VoiceCommand } from './types';

const EURO = new Intl.NumberFormat('de-DE', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
});

const SIGNED_EURO = new Intl.NumberFormat('de-DE', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
  signDisplay: 'always',
});

export const formatEuro = (amount: number): string => EURO.format(amount);

const ORDINAL = new Intl.PluralRules('en', { type: 'ordinal' });
const ORDINAL_SUFFIX: Record<string, string> = { one: 'st', two: 'nd', few: 'rd', other: 'th' };

/** "1st", "2nd", "5th". */
export const ordinal = (n: number): string => `${n}${ORDINAL_SUFFIX[ORDINAL.select(n)]}`;

/** "winner", "bankrupt · 5th", or null while still playing. */
export const placeLabel = (place: number | null): string | null =>
  place === null ? null : place === 1 ? 'winner' : `bankrupt · ${ordinal(place)}`;

/** First letter of a station or utility ("S" for Südbahnhof), for its tile; null otherwise. */
export function tileLetter(index: number): string | null {
  const square = BOARD[index];
  return square?.group === 'station' || square?.group === 'utility' ? square.name[0] : null;
}

export const squareName = (index: number): string => BOARD[index]?.name ?? `#${index}`;

export function playerName(id: string, players: Player[]): string {
  if (id === 'bank') return 'Bank';
  if (id.startsWith('square:')) return squareName(Number(id.slice(7)));
  return players.find((player) => player.id === id)?.name ?? id;
}

export function playerColor(name: string, players: Player[]): string {
  const index = players.findIndex((player) => player.name === name);
  return index === -1 ? 'text-stone-700' : PLAYER_COLORS[index % PLAYER_COLORS.length];
}

function formatChange(change: EventChange, players: Player[]): string {
  const name = playerName(change.target, players);
  const { field, before, after } = change;

  if (field === 'cash' && typeof before === 'number' && typeof after === 'number') {
    return `${name} ${SIGNED_EURO.format(after - before)}`;
  }
  if (field === 'position' && typeof after === 'number') {
    return `${name} → ${squareName(after)}`;
  }
  if (field === 'place' && typeof after === 'number') {
    return `${name} finishes ${ordinal(after)}`;
  }
  if (field === 'owner') {
    const from = playerName(String(before ?? 'bank'), players);
    const to = playerName(String(after ?? 'bank'), players);
    return `${name}: ${from} → ${to}`;
  }
  return `${name} ${field} ${String(before)} → ${String(after)}`;
}

export const formatChanges = (changes: EventChange[], players: Player[]): string =>
  changes.map((change) => formatChange(change, players)).join(' · ');

/** "1 House", "4 Houses", "Hotel", or "" for none. */
export const houseLabel = (houses: number): string =>
  houses === 5 ? 'Hotel' : houses > 1 ? `${houses} Houses` : houses === 1 ? '1 House' : '';

export function groupProperties(
  properties: Record<string, PropertyState>,
  owner: string
): PropertyGroupData[] {
  const owned = Object.entries(properties)
    .map(([square, property]) => ({ square: Number(square), property }))
    .filter(({ property }) => property.owner === owner)
    .sort((a, b) => a.square - b.square);

  return GROUP_ORDER.map((group) => ({
    group,
    properties: owned.filter(({ square }) => BOARD[square]?.group === group),
  })).filter((entry) => entry.properties.length > 0);
}

/** The log line for an event: the confirmed readback, or its type as a fallback. */
export const describeEntry = (entry: LogEntry): string =>
  entry.event.summary || entry.event.type.replaceAll('_', ' ');

/** A short reply like "ja" or "rückgängig", or null for anything else. */
export function voiceCommand(transcript: string): VoiceCommand | null {
  const text = transcript
    .toLowerCase()
    .replace(/[^\p{L}\s]/gu, '')
    .trim();
  const match = Object.entries(VOICE_COMMANDS).find(([, words]) => words.includes(text));
  return match ? (match[0] as VoiceCommand) : null;
}

function spokenChange(change: EventChange, players: Player[]): string | null {
  const name = playerName(change.target, players);
  const { field, before, after } = change;
  if (field === 'cash' && typeof before === 'number' && typeof after === 'number') {
    const delta = after - before;
    return `${name} ${delta < 0 ? 'zahlt' : 'bekommt'} ${Math.abs(delta)} Euro.`;
  }
  if (field === 'position' && typeof after === 'number')
    return `${name} zieht auf ${squareName(after)}.`;
  if (field === 'owner' && after)
    return `${name} gehört jetzt ${playerName(String(after), players)}.`;
  if (field === 'inJail' && after === true) return `${name} muss ins Gefängnis.`;
  return null;
}

/** What the app says after the parser answers: readback, computed effects, question or problem. */
export function proposalSpeech(proposal: Proposal, players: Player[]): string {
  if (proposal.problem) {
    return proposal.readback
      ? `${proposal.readback} ${SPOKEN.problem} ${proposal.problem}`
      : proposal.problem;
  }
  const effects = proposal.changes.map((change) => spokenChange(change, players));
  return [proposal.readback, ...effects.filter(Boolean), SPOKEN.question].join(' ');
}

export function groupBanterByTurn(lines: BanterLine[]): BanterChapter[] {
  const chapters: BanterChapter[] = [];
  for (const line of lines) {
    const last = chapters.at(-1);
    if (last?.turn === line.turn) last.lines.push(line);
    else chapters.push({ turn: line.turn, lines: [line] });
  }
  return chapters;
}

export const isStateUpdate = (event: GameEvent): event is StateUpdatedEvent =>
  event.type === 'state_updated';

export const isAgentReply = (event: GameEvent): boolean => event.type === 'agent_replied';

/** What Agent said last in static mode, or null. */
export const latestAgentSpeech = (log: LogEntry[]): string | null =>
  [...log].reverse().find((entry) => isAgentReply(entry.event))?.event.summary || null;

/** "200 €, Badstraße, 1 jail card" or "nothing". */
export function describeTradeSide(side: TradeSide): string {
  const parts = [
    side.cash ? formatEuro(side.cash) : '',
    ...side.squares.map(squareName),
    side.jailCards ? `${side.jailCards} jail card(s)` : '',
  ];
  return parts.filter(Boolean).join(', ') || 'nothing';
}

/** What the table is waiting for: a buy, an auction bid or a trade answer. */
export function describeWaiting(state: GameState): string[] {
  const { pending, offer, players } = state;
  const waiting: string[] = [];
  if (pending?.kind === 'buy') {
    waiting.push(
      `${playerName(pending.player ?? '', players)} to buy or decline ${squareName(pending.square)}`
    );
  } else if (pending) {
    const high = pending.bidder
      ? `${formatEuro(pending.bid)} by ${playerName(pending.bidder, players)}`
      : 'no bids yet';
    waiting.push(`auction of ${squareName(pending.square)} (${high})`);
  }
  if (offer) {
    waiting.push(
      `${playerName(offer.partner, players)} to answer ${playerName(offer.player, players)}'s offer: ` +
        `${describeTradeSide(offer.gives)} for ${describeTradeSide(offer.gets)}`
    );
  }
  return waiting;
}

/** Agent's newest update still in the log, for the dynamic-mode reply card. */
export function latestAgentUpdate(log: LogEntry[]): LogEntry | undefined {
  return [...log].reverse().find((entry) => isStateUpdate(entry.event));
}

const seconds = (ms: number | undefined) => `${((ms ?? 0) / 1000).toFixed(1)} s`;

/** One compact metrics line, e.g. "dynamic · 6.1 s · 1 try · 5.7k in / 1.2k out". */
export function describeMetric(metric: MetricRecord): string {
  if (metric.kind === 'undo') {
    return `undo ${metric.removed} after ${metric.secondsAfter} s (${metric.mode})`;
  }
  const tokens = (count = 0) => `${(count / 1000).toFixed(1)}k`;
  const input = (metric.inputTokens ?? 0) + (metric.cacheReadTokens ?? 0);
  const tries = metric.attempts === 1 ? '1 try' : `${metric.attempts ?? 0} tries`;
  return [
    metric.kind === 'decision' ? 'agent decision' : metric.mode,
    seconds(metric.latencyMs),
    tries,
    `${tokens(input)} in / ${tokens(metric.outputTokens)} out`,
    metric.outcome,
  ].join(' · ');
}

/** Averages over the phrase metrics, for the header of the metrics tab. */
export function summarizeMetrics(metrics: MetricRecord[]): string {
  const phrases = metrics.filter((metric) => metric.kind === 'phrase');
  const undos = metrics.length - phrases.length;
  if (!phrases.length) return `No phrases yet · ${undos} undos`;
  const total = phrases.reduce((sum, metric) => sum + (metric.latencyMs ?? 0), 0);
  const failed = phrases.filter((m) => m.outcome === 'failed' || m.outcome === 'problem');
  return `${phrases.length} phrases · avg ${seconds(total / phrases.length)} · ${failed.length} failed · ${undos} undos`;
}

export const clamp = (value: number, min: number, max: number) =>
  Math.min(Math.max(value, min), max);

/** Pointer position in % of an element's box. */
export const pointerPercent = (event: { clientX: number; clientY: number }, element: Element) => {
  const rect = element.getBoundingClientRect();
  return {
    x: ((event.clientX - rect.left) / rect.width) * 100,
    y: ((event.clientY - rect.top) / rect.height) * 100,
  };
};

/** Pointer handlers that capture the pointer on press and report moves until release. */
export const dragHandlers = (onMove: (event: PointerEvent<HTMLElement>) => void) => ({
  onPointerDown: (event: PointerEvent<HTMLElement>) => {
    event.preventDefault(); // no text selection while dragging
    event.stopPropagation(); // a handle inside a divider shouldn't also drag the divider
    event.currentTarget.setPointerCapture(event.pointerId);
  },
  onPointerMove: (event: PointerEvent<HTMLElement>) => {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) onMove(event);
  },
});

/** The new-game form for the current game: same players, Agent and rules. */
export const formFromState = (state: GameState): NewGameForm => ({
  players: state.players.map((player) => player.name),
  agent: Math.max(
    state.players.findIndex((player) => player.isAgent),
    0
  ),
  rules: state.rules,
});

/** Matches the backend's player ids: names must differ in their letters and digits. */
const nameKey = (name: string, index: number) =>
  name.toLowerCase().replace(/[^a-z0-9]/g, '') || `p${index + 1}`;

/** Why the form can't start a game, or null. */
export function setupProblem(form: NewGameForm): string | null {
  const names = form.players.map((name) => name.trim());
  if (names.some((name) => !name)) return 'Every player needs a name';
  if (new Set(names.map(nameKey)).size !== names.length) return 'Player names must differ';
  return null;
}

export const setupFromForm = (form: NewGameForm): NewGameSetup => ({
  players: form.players.map((name) => name.trim()),
  agent: form.players[form.agent].trim(),
  rules: form.rules,
});

export const turnPage = (turn: number, size: number): number => Math.floor((turn - 1) / size);

const turnRows = (container: HTMLElement) => [
  ...container.querySelectorAll<HTMLElement>('[data-turn]'),
];

export function topVisibleTurn(container: HTMLElement): number | null {
  const top = container.getBoundingClientRect().top;
  const row = turnRows(container).find((el) => el.getBoundingClientRect().bottom > top);
  return row ? Number(row.dataset.turn) : null;
}

// No row at or after `turn` (nobody spoke since): scroll to the bottom.
export function scrollToTurn(container: HTMLElement, turn: number): void {
  const row = turnRows(container).find((el) => Number(el.dataset.turn) >= turn);
  const offset = row && row.getBoundingClientRect().top - container.getBoundingClientRect().top;
  container.scrollTo({
    top: offset === undefined ? container.scrollHeight : container.scrollTop + offset,
  });
}
