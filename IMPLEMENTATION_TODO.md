# Monopoly Night: AI Player Handoff

## Overview

We're building a local web app that lets a Fable instance play Monopoly as a full player at a physical table. Humans keep the real board, dice and banter. The app holds the exact game state, so the AI never has to remember anything between turns.

- **Physical side:** real board, real dice. A human proxy moves Fable's piece and handles its cash and deeds.
- **Digital side:** a laptop or TV next to the board runs the app. It listens to the table, keeps an append-only event log and calls the Anthropic API.
- **Two models:** Haiku turns spoken game inputs into structured events and reads them back. Fable makes Fable's decisions.
- **Goal:** zero memory drift. Every Fable call starts fresh with the full current state.

## Game loop

Humans enter every game input by button and voice. Fable acts only when a decision is waiting for it.

![Game loop](game-loop.png)

Fable's actions go back through the same checker as human inputs, so the loop repeats until no decision is waiting for Fable. The app tracks the turn phase (pre-roll, move, post-move, end of turn) and calls Fable at each one that needs it, plus on interrupts: auctions, trade offers to Fable, and debts Fable can't pay.

## Settled design decisions

These are agreed and shouldn't change during the build.

1. **Push-to-talk for game inputs.** Only speech recorded while the button is held counts as a game event. Everything else goes into the banter log as context.
2. **Haiku parses, the app reads back.** Haiku turns free phrasing ("Alice got a seven") into a structured event, checks it against the state and proposes it. The app reads it back aloud, and nothing is applied until someone confirms.
3. **Append-only event log is the source of truth.** The state is derived from the log. Undo means dropping the last event and replaying. The log is saved to disk after every event.
4. **The state holds every number.** Positions, cash, rents due, buildings left in the bank and so on are all stored or computed by the app, so neither model does avoidable arithmetic.
5. **Fable is stateless per call.** Every call sends the rules, board table, full state, recent events and the latest banter chapter. No long conversation history.
6. **Rules go in every call, cached.** Rules and board table sit in a fixed prompt prefix with prompt caching. Sending them only every 20 turns would bring drift back.
7. **Fable replies in two parts.** A `speech` part for text-to-speech and an `actions` part in JSON. Actions go straight to the checker and are applied, never routed back through speech and Haiku.
8. **Fable keeps a notes field.** Fable reads it at the start of every call and may overwrite it at the end, so plans survive between stateless calls.
9. **A thin checker guards every change.** About 100 lines of code that test consistency. It doesn't need to understand Monopoly strategy.
10. **Trades: banter streams, commit via button.** The negotiation is logged as banter so Fable can learn from it. The deal is committed with one button phrase and confirmed by both parties. Fable never commits a trade alone.
11. **Physical dice, entered by humans.** Fable never rolls.

## Open questions

- **Edition:** which board? German classic (Schlossallee, Parkstraße) or another, and DM or Euro amounts?
- **House rules:** auctions, Free Parking pot, double salary on GO, jail rules, starting cash. Default to the official rules until decided.
- **Who computes landing effects?** Either the app derives landing square, rent and passing GO from "Alice rolled 7", or players say more and Haiku does the math. The checker is needed either way.
- **Speech-to-text:** which service, and does it separate speakers? Banter without speaker names is much less useful to Fable.
- **Button hardware:** an on-screen button, a USB foot pedal or a cheap Bluetooth clicker?
- **Proxy player's role:** does the proxy only roll and move for Fable, or also confirm Fable's actions before they apply?
- **Opponent-turn commentary:** call Fable after each opponent turn with a "comment or PASS" option, or only at its own decision points?

## Todo

Build in this order. Phase 1 is the part that won't change, whatever we decide later.

### Phase 1: Foundations

- [ ] **Board data file:** all 40 squares with names, prices, rent per house count, house costs, mortgage values and color groups, as one JSON file.
- [ ] **Card decks file:** every Chance and Community Chest card as structured data (text, effect type, amount or target square).
- [ ] **House rules config:** switches for auctions, Free Parking, GO salary, jail, starting cash, building limits and bankruptcy. Official rules as defaults.
- [ ] **Game state schema:** players, cash, positions, ownership, houses, mortgages, jail status and turns served, doubles count, Get Out of Jail Free cards, bank's remaining houses and hotels (32/12), Free Parking pot, current phase, pending decision, Fable's notes.
- [ ] **Event log format:** append-only events with ID, timestamp, type, data and source (human, Haiku, Fable). Written to disk after every event.
- [ ] **Reducer:** a function that rebuilds the state from the event log. This is what makes undo and replay work.
- [ ] **Checker:** money conserved across players and bank, position = old + roll mod 40, single ownership, houses ≤ 5, building stock respected, no negative cash without a flagged debt.

### Phase 2: Game loop

- [ ] **Phase state machine:** pre-roll → move → post-move → end of turn, with doubles looping back, plus interrupts for auctions, trade offers and debts.
- [ ] **Event types and phrase grammar:** each event with its canonical phrase, required fields and what the app computes automatically.
- [ ] **Haiku parser prompt:** transcript plus current state in, proposed event JSON plus readback sentence out, with rejection of impossible inputs.
- [ ] **Fable decision prompt:** cached prefix (rules, board, cards, house rules) plus state, recent events, banter chapter, notes and the pending decision.
- [ ] **Fable reply schema:** `speech`, `actions[]` and `notes`.
- [ ] **Action tools:** buy, pass, bid, build, sell, mortgage, unmortgage, propose trade, accept or decline trade, pay jail fine, use jail card, end turn.
- [ ] **Undo rule:** undo rewinds to an event, and if Fable acted after it, Fable is asked again.

### Phase 3: Voice and table UX

- [ ] **Push-to-talk button** wired to recording.
- [ ] **Speech-to-text** for the button channel and the always-on banter channel, with speaker labels if possible.
- [ ] **Banter log** split into chapters, one per turn.
- [ ] **Text-to-speech** for readbacks and Fable's speech.
- [ ] **Confirm or undo flow** for every readback, by voice or button.
- [ ] **Table display:** live cash, properties, buildings, whose turn, a "Fable is thinking" indicator.

### Phase 4: Hardening

- [ ] **Crash recovery:** reload from the event log on startup.
- [ ] **Dry run:** a scripted game of 20–30 turns through the loop before game night.
- [ ] **Cost and latency check:** confirm caching works and measure time per Fable decision.

## References

None of these have been tested. They're worth a look before building our own pieces.

- [monopoly-mcp](https://www.pkgstats.com/pkg:monopoly-mcp): an npm package with a Monopoly engine and an MCP layer of tools and resources. Check whether it accepts external dice rolls.
- [Clarkliu97/monopoly](https://github.com/Clarkliu97/monopoly): a Python rules engine covering auctions, mortgages, trades, cards and save/restore. A good reference for state fields.
- [hkwu/Monopoly](https://github.com/hkwu/Monopoly): board definitions as JSON files, including the 2008 US Standard Edition.
- [Settlers Game Notation](https://github.com/dnmfarrell/settlers-game-notation): a JSON schema for logging Catan games. Monopoly has nothing comparable, but it's a useful model for the event log format.
- [Claude voice mode help](https://support.claude.com/en/articles/11101966): background on why the app handles turn-taking instead of the consumer voice mode.
