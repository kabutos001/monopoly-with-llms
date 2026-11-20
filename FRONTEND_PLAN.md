# Frontend Plan: Table Display v1

The first version of the screen that sits next to the physical board. Its job is to let humans check, at a glance, that every event was applied correctly. Looks come later.

## Decisions

- **Edition:** German classic (Schlossallee, Parkstraße) with amounts in euros.
- **Theme:** light. The logs are coloured monospace text on a light background, so their colours must be dark enough to read.
- **Undo:** in the middle column. For now there's one global "Undo last event" button. Rewinding to any event comes once the reducer exists.
- **The big button is push-to-talk for game inputs, not "talk to Fable".** Fable is called automatically when a decision is waiting for it (see [IMPLEMENTATION_TODO.md](IMPLEMENTATION_TODO.md), design decision 1). Speech outside the button is banter.
- **Single page, three columns.** Each column scrolls on its own and the page fills the screen height. Widths are roughly 1fr / 1.6fr / 1fr.

## Layout

```
┌──────────────┬──────────────────────────────┬──────────────────┐
│ PLAYERS      │ Turn 14 · Alice · POST-MOVE  │ EVENT LOG        │
│              │                              │ #41 human        │
│ Alice  1.420€│ ┌─ READBACK ───────────────┐ │  Alice rolled 7  │
│ @ Elisenstr. │ │ "Alice rolled 7, lands   │ │  → Elisenstraße  │
│ brown: Bad-  │ │  on Elisenstraße, pays   │ │  Alice -6 · Bob +6│
│  str. (1H)   │ │  6 € to Bob"             │ │ #42 fable        │
│              │ │ [Confirm]     [Reject]   │ │  buys Südbahnhof │
│ Bob    1.610€│ └──────────────────────────┘ │  Fable -200      │
│ Fable    980€│                              ├──────────────────┤
│ jail 1/3     │      ( HOLD TO SPEAK )       │ BANTER           │
│              │  [ type a phrase…    ] [↵]   │ ── turn 14 ──    │
│ BANK         │                              │ Bob: no way      │
│ houses 28/32 │  Fable: thinking…            │ Fable: watch me  │
│ hotels 12/12 │  last: "I'll buy it."        │                  │
│ FP pot 0€    │       [Undo last event]      │                  │
└──────────────┴──────────────────────────────┴──────────────────┘
```

### Left: players and bank

Mostly text in monospace, so the numbers line up.

- **One card per player:**
  - name and cash in €
  - current square
  - jail status and turns served
  - Get Out of Jail Free cards
  - properties grouped by colour group, with houses, hotel and mortgaged markers
- **Bank block:** houses left (out of 32), hotels left (out of 12) and the Free Parking pot.

### Middle: turn console

From top to bottom:

1. **Turn header:** turn number, current player and phase (pre-roll, move, post-move, end of turn).
2. **Readback card:** the proposed event as a sentence, with **Confirm** and **Reject** buttons. Reject throws the proposal away. Nothing has been applied yet at this point.
3. **Push-to-talk button:** large, press and hold.
4. **Typed phrase input:** a fallback until speech-to-text exists (Phase 3), and a backup afterwards.
5. **Fable status:** idle or thinking, plus Fable's last speech.
6. **Undo last event:** drops the last applied event and replays the log. This is different from Reject, which only discards a proposal.

**Later: the board view.** A real board is empty in the middle. The board will be an 11×11 CSS grid around the turn console. That way the board view needs no extra layout and the three columns stay as they are. The board will be a schematic: square name, colour strip, owner and buildings, not a copy of the board art.

### Right: logs

- **Event log (top):** one line per event, with event ID, source (human, Haiku or Fable) and a summary, coloured by source. Under each event, a dimmer line shows what it changed (`Alice -6 · Bob +6`). That makes "applied correctly?" a single glance. It scrolls to the newest event automatically.
- **Banter log (bottom):** the same style, split into one chapter per turn and coloured by speaker.

**Needed from the backend:** each event in the log carries the changes it caused, as a list of `{ player, field, before, after }`. The reducer already computes these, so it only has to return them.

## Data

The backend doesn't exist yet, so v1 runs on mock data.

- `src/types/game.ts` holds the types `GameState`, `Player`, `GameEvent`, `EventChange` and `BanterLine`. They follow the state schema and event format in the todo.
- `pages/Table/mock.ts` holds a mid-game state using German square names and € amounts.
- A single `useGameState` hook returns the mock. Later it switches to fetch plus SSE or WebSocket, and no component has to change.
- Confirm, Reject, Undo, push-to-talk and the phrase input only log to the console until the backend exists.
- No new dependencies.

## Files

The files are split according to the rules in CLAUDE.md.

```
src/types/game.ts
src/pages/Table/
  index.tsx, types.ts, constants.ts (colours), utils.ts (€ formatting), mock.ts, useGameState.ts
  components/
    PlayersPanel, PlayerCard, PropertyGroup, BankSummary
    TurnConsole, TurnHeader, ReadbackCard, PushToTalkButton, PhraseInput, FableStatus, UndoButton
    EventLog, EventLine, BanterLog, BanterLine
```

## Template cleanup

**Remove:**
- the `pages/TeamMembers` example page
- `api/team-members.ts`
- `types/api.ts` (only the template uses it)
- `App.css`, which is never imported
- `assets/react.svg`

**Keep for now:** the backend `team_members` example. It gets removed when backend work starts.
