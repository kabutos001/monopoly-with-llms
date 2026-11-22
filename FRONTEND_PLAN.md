# Frontend Plan: Table Display v1

The first version of the screen that sits next to the physical board. Its job is to let humans check, at a glance, that every event was applied correctly. Looks come later.

## Decisions

- **Edition:** German classic (Schlossallee, Parkstraße) with amounts in euros.
- **Theme:** light. The logs are coloured monospace text on a light background, so their colours must be dark enough to read.
- **Undo:** "Undo last event" in the middle column, and "undo to here" on each event-log line, which drops that event and everything after it. If the agent acted after it, the agent is asked again.
- **The big button is push-to-talk for game inputs, not "talk to the agent".** The agent is called automatically when a decision is waiting for it (see [IMPLEMENTATION_TODO.md](IMPLEMENTATION_TODO.md), design decision 1). Speech outside the button is banter.
- **Single page, three columns.** Each column scrolls on its own and the page fills the screen height. Widths are roughly 1fr / 1.6fr / 1fr.

## Layout

```
┌──────────────┬──────────────────────────────┬──────────────────┐
│ PLAYERS      │ Turn 14 · Alice · POST-MOVE  │ EVENT LOG        │
│              │                              │ #41 human        │
│ Alice  1.420€│ ┌─ READBACK ───────────────┐ │  Alice rolled 7  │
│ @ Elisenstr. │ │ "Alice rolled 7, lands   │ │  → Elisenstraße  │
│ brown: Bad-  │ │  on Elisenstraße, pays   │ │  Alice -6 · Bob +6│
│  str. (1H)   │ │  6 € to Bob"             │ │ #42 agent        │
│              │ │ [Confirm]     [Reject]   │ │  buys Südbahnhof │
│ Bob    1.610€│ └──────────────────────────┘ │  Agent -200      │
│ Agent    980€│                              ├──────────────────┤
│ jail 1/3     │      ( HOLD TO SPEAK )       │ BANTER           │
│              │  [ type a phrase…    ] [↵]   │ ── turn 14 ──    │
│ BANK         │                              │ Bob: no way      │
│ houses 28/32 │  Agent: thinking…            │ Agent: watch me  │
│ hotels 12/12 │  last: "I'll buy it."        │                  │
│ FP pot 0€    │       [Undo last event]      │                  │
└──────────────┴──────────────────────────────┴──────────────────┘
```

### Left: players and bank

Mostly text in monospace, so the numbers line up.

- **One card per player, collapsible:**
  - first row: name (the agent's with an outlined AI tile), current square and cash in €
  - collapsed: one tile per property, colour groups split by a line; stations and utilities show their initial, mortgaged tiles are struck through. Bankrupt players are a single line with their place instead of cash.
  - expanded: bankrupt place or winner, debt, jail status and turns served, Get Out of Jail Free cards, and one line per property with houses or hotel in a column
- **Bank block:** houses left (out of 32), hotels left (out of 12) and the Free Parking pot.

### Middle: turn console

From top to bottom:

1. **Turn header:** turn number, current player and phase (pre-roll, move, post-move, end of turn).
2. **Readback card:** the proposed event as a sentence, with **Confirm** and **Reject** buttons. Reject throws the proposal away. Nothing has been applied yet at this point.
3. **Push-to-talk button:** large, press and hold.
4. **Typed phrase input:** a backup for speech-to-text.
5. **Agent status:** idle or thinking, plus the agent's last speech.
6. **Undo last event:** drops the last applied event and replays the log. This is different from Reject, which only discards a proposal.

**Later: the board view.** A real board is empty in the middle. The board will be an 11×11 CSS grid around the turn console. That way the board view needs no extra layout and the three columns stay as they are. The board will be a schematic: square name, colour strip, owner and buildings, not a copy of the board art.

### Right: logs

- **Event log (top):** one line per event, with event ID, source (human, parser or agent) and a summary, coloured by source. Each line is a title that folds out into titled sections: the phrase and the agent's steps (dynamic mode) and what it changed (`Alice -6 · Bob +6`). Lines where the agent awaits an answer are amber. It scrolls to the newest event automatically.
- **Banter log (bottom):** the same style, split into one chapter per turn and coloured by speaker.

**Needed from the backend:** each event in the log carries the changes it caused, as a list of `{ player, field, before, after }`. The reducer already computes these, so it only has to return them.

## Data

- `src/types/game.ts` holds the types `GameState`, `Player`, `GameEvent`, `EventChange` and `BanterLine`. They follow the state schema and event format in the todo.
- `src/api/game.ts` covers load, propose, apply, update (dynamic mode), mode switch, undo, banter and metrics. `src/api/voice.ts` covers transcription and speech, both proxied through the backend so the ElevenLabs key stays server-side.
- A single `useGameState` hook owns the game state and the voice flow: push-to-talk → transcribe → propose → read back → confirm. Phrases are queued and handled in the order they were spoken. `useBanterMic` records the always-on banter channel in chunks.
- No SSE or WebSocket yet. The state is refetched after each action, and metrics are polled.
- No new dependencies.

## Files

The files are split according to the rules in CLAUDE.md.

```
src/types/game.ts
src/api/
  client.ts, game.ts, voice.ts
src/pages/Table/
  index.tsx, types.ts, constants.ts (colours), utils.ts (€ formatting), board.ts
  useGameState.ts, tableReducer.ts, newGameReducer.ts, audio.ts, useBanterMic.ts, useMetrics.ts,
    useScrollToBottom.ts, useLayout.ts
  components/
    PlayersPanel, PlayerCard (collapsible), PropertyGroup, PropertyItem, PropertySquares,
      PropertySquareGroup, PropertySquare, BankSummary
    TurnConsole, TurnHeader, ModeToggle, ReadbackCard, AgentReplyCard, StepList,
      PushToTalkButton, PhraseInput, VoiceStatus, AgentStatus, UndoButton, ResetButton
    PlayerRow, RuleInput (new-game dialog); Divider, JunctionHandle (resizable columns)
    LogTabs, Panel, EventLog, EventLine, EventDetails, DetailSection, BanterLog, BanterChapter, BanterLine, BanterToggle,
      MetricsLog, MetricLine, ExpensesTable, ExpenseRow
```
