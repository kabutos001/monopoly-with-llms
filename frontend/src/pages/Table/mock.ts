import type { GameSnapshot, Proposal } from '../../types/game';

// Offline fixture, not used at runtime. To view the UI without the backend, dispatch
// { type: 'GAME_LOADED', game: MOCK_GAME } in useGameState instead of calling getGame().

const player = (id: string, name: string, cash: number, position: number) => ({
  id,
  name,
  isFable: id === 'fable',
  cash,
  position,
  inJail: false,
  jailTurns: 0,
  jailCards: 0,
  bankrupt: false,
});

export const MOCK_GAME: GameSnapshot = {
  state: {
    rules: {
      startingCash: 1500,
      goSalary: 200,
      doubleSalaryOnGo: false,
      freeParkingPot: false,
      auctions: true,
      jailFine: 50,
      maxJailTurns: 3,
      bankHouses: 32,
      bankHotels: 12,
    },
    players: [
      { ...player('alice', 'Alice', 1420, 1), jailCards: 1 },
      player('bob', 'Bob', 1610, 8),
      { ...player('fable', 'Fable', 980, 10), inJail: true },
    ],
    properties: {
      '1': { owner: 'alice', houses: 2, mortgaged: false },
      '3': { owner: 'alice', houses: 2, mortgaged: false },
      '11': { owner: 'alice', houses: 0, mortgaged: true },
      '8': { owner: 'bob', houses: 0, mortgaged: false },
      '15': { owner: 'bob', houses: 0, mortgaged: false },
      '24': { owner: 'bob', houses: 0, mortgaged: false },
      '5': { owner: 'fable', houses: 0, mortgaged: false },
      '23': { owner: 'fable', houses: 0, mortgaged: false },
      '39': { owner: 'fable', houses: 0, mortgaged: false },
    },
    bank: { houses: 28, hotels: 12, freeParkingPot: 0, balance: -510 },
    turn: 14,
    currentPlayer: 'alice',
    phase: 'pre-roll',
    doublesCount: 0,
    lastRoll: null,
    pending: null,
    fableNotes: '',
    mode: 'static',
  },
  log: [
    {
      turn: 12,
      event: {
        id: 32,
        timestamp: '2026-11-20T20:42:05Z',
        source: 'haiku',
        summary: 'Bob würfelt eine 11.',
        type: 'dice_rolled',
      },
      changes: [
        { target: 'bob', field: 'position', before: 37, after: 8 },
        { target: 'bob', field: 'cash', before: 1510, after: 1710 },
      ],
    },
    {
      turn: 12,
      event: {
        id: 33,
        timestamp: '2026-11-20T20:42:31Z',
        source: 'haiku',
        summary: 'Bob kauft die Elisenstraße.',
        type: 'property_bought',
      },
      changes: [
        { target: 'bob', field: 'cash', before: 1710, after: 1610 },
        { target: 'square:8', field: 'owner', before: null, after: 'bob' },
      ],
    },
    {
      turn: 13,
      event: {
        id: 35,
        timestamp: '2026-11-20T20:43:22Z',
        source: 'haiku',
        summary: 'Fable würfelt eine 7.',
        type: 'dice_rolled',
      },
      changes: [
        { target: 'fable', field: 'position', before: 23, after: 10 },
        { target: 'fable', field: 'inJail', before: false, after: true },
      ],
    },
  ],
  banter: [
    { id: 1, turn: 13, speaker: 'Bob', text: 'Go directly to jail. Do not pass Los.' },
    {
      id: 2,
      turn: 13,
      speaker: 'Fable',
      text: 'Rules are rules. Schlossallee will still be mine.',
    },
    { id: 3, turn: 14, speaker: 'Alice', text: 'Come on, seven!' },
  ],
};

export const MOCK_PROPOSAL: Proposal = {
  events: [],
  readback: 'Alice würfelt eine 7.',
  changes: [
    { target: 'alice', field: 'position', before: 1, after: 8 },
    { target: 'alice', field: 'cash', before: 1420, after: 1414 },
    { target: 'bob', field: 'cash', before: 1610, after: 1616 },
  ],
  problem: null,
};
