# Monopoly Night: AI Player Handoff

## Overview

We're building a local web app that lets an LLM play Monopoly as a full player at a physical table. Humans keep the real board, dice and banter. The app holds the exact game state, so the AI never has to remember anything between turns.

- **Physical side:** real board, real dice. A human proxy moves the agent's piece and handles its cash and deeds.
- **Digital side:** a laptop or TV next to the board runs the app. It listens to the table, keeps an append-only event log and calls the model APIs (Anthropic or OpenAI).
- **Two model roles:** the parser turns spoken game inputs into structured events and reads them back. The agent is the AI player and makes its decisions. Each role's model is one setting.
- **Goal:** zero memory drift. Every agent call starts fresh with the full current state.

## Game loop

Humans enter every game input by button and voice. The agent acts only when a decision is waiting for it.

![Game loop](game-loop.png)

The agent's actions go back through the same checker as human inputs, so the loop repeats until no decision is waiting for the agent. The app tracks the turn phase (pre-roll, move, post-move, end of turn) and calls the agent at each one that needs it, plus on interrupts: auctions, trade offers to the agent, and debts it can't pay.

## Settled design decisions

These are agreed and shouldn't change during the build.

1. **Push-to-talk for game inputs.** Only speech recorded while the button is held counts as a game event. Everything else goes into the banter log as context.
2. **An LLM parses, the app reads back.** The parser turns free phrasing ("Alice got a seven") into a structured event, checks it against the state and proposes it. The app reads it back aloud, and nothing is applied until someone confirms.
3. **Append-only event log is the source of truth.** The state is derived from the log. Undo means dropping the last event and replaying. The log is saved to disk after every event.
4. **The state holds every number.** Positions, cash, rents due, buildings left in the bank and so on are all stored or computed by the app, so neither model does avoidable arithmetic.
5. **The agent is stateless per call.** Every call sends the rules, board table, full state, recent events and the latest banter chapter. No long conversation history.
6. **Rules go in every call, cached.** Rules and board table sit in a fixed prompt prefix with prompt caching. Sending them only every 20 turns would bring drift back.
7. **The agent replies in two parts.** A `speech` part for text-to-speech and an `actions` part in JSON. Actions go straight to the checker and are applied, never routed back through speech and the parser.
8. **The agent keeps a notes field.** It reads it at the start of every call and may overwrite it at the end, so plans survive between stateless calls.
9. **A thin checker guards every change.** About 100 lines of code that test consistency. It doesn't need to understand Monopoly strategy.
10. **Trades: banter streams, commit via button.** The negotiation is logged as banter so the agent can learn from it. The deal is committed with one button phrase and confirmed by both parties. The agent never commits a trade alone.
11. **Physical dice, entered by humans.** The agent never rolls.

## Decided since

- **Edition:** German classic (Schlossallee, Parkstraße) with Euro amounts.
- **Landing effects:** the app computes landing square, rent, GO salary, taxes and jail from the dice. Players only say the roll.
- **Speech:** ElevenLabs for both directions (Scribe STT, Flash v2.5 TTS), same setup as hackathon_syn. The models get no audio in or out, so the agent speaks through ElevenLabs too. The backend proxies both (`/api/voice`), so `ELEVENLABS_API_KEY` stays in `backend/.env` and never reaches the browser.
- **Speaker labels:** Scribe diarization per 20-second banter chunk. Labels ("Sprecher 1") are not stable across chunks.
- **Button:** on-screen push-to-talk, also the Space key. Hardware is still open.
- **AI models:** one setting per role, `<provider>:<model>` with provider `anthropic` or `openai` (`PARSER_MODEL`, `AGENT_MODEL`). `app/llm.py` runs one provider-neutral tool loop for every model call, so callers never touch an SDK. Haiku is the default for both roles during development; the agent's model is picked at the very end.
- **Names:** the AI player is "the agent" in code, data and UI (`app/agent.py`, `isAgent`, `agent_replied`, source `agent`), and the parser is `app/llm_parser.py` (source `parser`). Both were named after Claude models (Fable, Haiku) while only those were planned. Old saves were migrated.
- **Saves:** JSON-lines files in the gitignored `saves/` folder, not Postgres. One folder per game, named by its game id.
- **Static and dynamic mode** (switchable mid-game, undoable). Static: the rules engine computes and enforces everything, the parser only parses, the table confirms. Dynamic: the agent keeps the books from minimal spoken facts, works out what must have happened in between, asks when unsure, and its updates apply without confirmation; undo is the only safety net. Dynamic mode deliberately bends decision 2 (confirm before apply) and decision 4 (the app does the arithmetic) to test how far the model gets on its own. Switching back to static runs the checker on the agent's books.

## Open questions

- **Card decks:** texts and amounts in `cards_de.json` are from memory; check them against the physical decks.
- **House rules:** auctions, Free Parking pot, double salary on GO, jail rules, starting cash. Default to the official rules until decided.
- **Button hardware:** keep the on-screen button, or add a USB foot pedal or a Bluetooth clicker?
- **Proxy player's role:** does the proxy only roll and move for the agent, or also confirm the agent's actions before they apply?
- **Agent model for game night:** Claude Fable or an OpenAI model? Decide after the cost and latency check.
- **Opponent-turn commentary:** call the agent after each opponent turn with a "comment or PASS" option, or only at its own decision points?

## Todo

Build in this order. Phase 1 is the part that won't change, whatever we decide later.

### Phase 1: Foundations

- [x] **Board data file:** all 40 squares with names, prices, rent per house count, house costs, mortgage values and color groups, as one JSON file.
- [x] **Card decks file:** every Chance and Community Chest card as structured data (text, effect type, amount or target square).
- [x] **House rules config:** switches for auctions, Free Parking, GO salary, jail, starting cash, building limits and bankruptcy. Official rules as defaults.
- [x] **Game state schema:** players, cash, positions, ownership, houses, mortgages, jail status and turns served, doubles count, Get Out of Jail Free cards, bank's remaining houses and hotels (32/12), Free Parking pot, current phase, pending decision, the agent's notes.
- [x] **Event log format:** append-only events with ID, timestamp, type, data and source (human, parser, agent). Written to disk after every event.
- [x] **Reducer:** a function that rebuilds the state from the event log. This is what makes undo and replay work.
- [x] **Checker:** money conserved across players and bank, position = old + roll mod 40, single ownership, houses ≤ 5, building stock respected, no negative cash without a flagged debt.

### Phase 2: Game loop

- [x] **Phase state machine:** pre-roll → move → post-move → end of turn, with doubles looping back, plus interrupts for auctions, trade offers and debts. _Live bidding (`bid_placed`, the close must sell to the highest bidder) and trade offers (`trade_proposed` → `trade_accepted`/`trade_declined`) added._
- [ ] **Event types and phrase grammar:** each event with its canonical phrase, required fields and what the app computes automatically. _Event types done (21, in `events.py`). The parser handles free phrasing, so no fixed grammar yet._
- [x] **Parser prompt:** transcript plus current state in, proposed event JSON plus readback sentence out, with rejection of impossible inputs.
- [x] **Agent decision prompt:** cached prefix (rules, board, cards, house rules) plus state, recent events, banter chapter, notes and the pending decision. _`app/decide.py`. House rules travel in the state, not the cached prefix._
- [x] **Agent reply schema:** `speech`, `actions[]` and `notes`. _One `decide` tool call; saved as the agent's action events plus a closing `agent_replied`._
- [x] **Action tools:** buy, pass, bid, build, sell, mortgage, unmortgage, propose trade, accept or decline trade, pay jail fine, use jail card, end turn. _Actions are the event schemas minus the fields the app fills in, plus bankruptcy. If the agent leaves its finished turn open, the app ends it._
- [x] **Undo rule:** undo rewinds to an event, and if the agent acted after it, the agent is asked again. _"Undo to here" on each event-log line; the table asks the agent automatically whenever `agentDecision` is set._

### Phase 3: Voice and table UX

Voice was tested end-to-end on 2026-11-20, with the backend running locally via `uv run uvicorn`.

- [x] **Push-to-talk button** wired to recording.
- [x] **Speech-to-text** for the button channel and the always-on banter channel, with speaker labels if possible.
- [x] **Banter log** split into chapters, one per turn.
- [x] **Text-to-speech** for readbacks and the agent's speech.
- [x] **Confirm or undo flow** for every readback, by voice or button.
- [x] **Several events per phrase** and a phrase queue, so the table can keep talking.
- [x] **Dynamic mode:** the agent keeps the books (`app/agent.py`), with a metrics tab for latency, tokens, retries, inferred steps and silent checker results.
- [x] **Table display:** live cash, properties, buildings, whose turn, an "agent is thinking" indicator.

### Phase 4: Hardening

- [x] **Crash recovery:** reload from the event log on startup.
- [x] **Game setup:** "New game…" dialog for player names, turn order, which seat is the agent, and house rules. The old game stays in its folder in `saves/`.
- [x] **Model choice:** provider-neutral model calls (`app/llm.py`), Anthropic and OpenAI (Responses API), one model setting per role.
- [x] **Dry run:** a scripted game of 20–30 turns through the loop before game night.
- [ ] **Replay bench:** replay recorded transcripts through both modes and compare the final states.
- [ ] **Cost and latency check:** confirm caching works and measure time per agent decision, for each candidate agent model.

### Phase 5: Feedback and further improvement ideas

1. Die Modelle anweisen, von sich aus Deals machen zu wollen
2. das modell soll nicht die fragen doppelt stellen am ende falls es eine gibt _Done: the agent ends `say` with its question and sets `awaitsAnswer`; the app speaks and shows `say` only, and the card turns amber while waiting._
3. Deals anderer Leute aus dem Banter, welche nicht offizielle calls sind raushörbar und auswertbar machen
4. calculate total tax payed over the whole game (filterfunktionen implementieren) _Done as running totals per player of everything paid to the bank and into the pot (`paidToBank`, `paidToPot`), shown in the "Expenses" tab. Static mode counts in `transfer()`; in dynamic mode the agent keeps them like cash._
5. wenn jemand bankrupt geht, angeben wievielter Platz er geworden ist _Done: `place` is computed by the app in both modes; the last one standing is 1st._
6. calculate a running percentage of winning chances after every turn for every player
7. zwei große visuelle würfel, sodass man würfe leichter eingeben kann als reden oder tippen
8. declutter the information, ist vieles doppelt im grünen und im log dann _Done: the reply card shows only the phrase and the agent's answer; steps and changes fold out under each event-log line._
9. games eine gameID geben, damit saven zuordbar wird _Done: one folder per game, `saves/<game id>/`; old saves migrated._

## References

None of these have been tested. They're worth a look before building our own pieces.

- [monopoly-mcp](https://www.pkgstats.com/pkg:monopoly-mcp): an npm package with a Monopoly engine and an MCP layer of tools and resources. Check whether it accepts external dice rolls.
- [Clarkliu97/monopoly](https://github.com/Clarkliu97/monopoly): a Python rules engine covering auctions, mortgages, trades, cards and save/restore. A good reference for state fields.
- [hkwu/Monopoly](https://github.com/hkwu/Monopoly): board definitions as JSON files, including the 2008 US Standard Edition.
- [Settlers Game Notation](https://github.com/dnmfarrell/settlers-game-notation): a JSON schema for logging Catan games. Monopoly has nothing comparable, but it's a useful model for the event log format.
- [Claude voice mode help](https://support.claude.com/en/articles/11101966): background on why the app handles turn-taking instead of the consumer voice mode.
