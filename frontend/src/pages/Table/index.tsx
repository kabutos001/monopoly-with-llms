import BanterLog from './components/BanterLog';
import EventLog from './components/EventLog';
import PlayersPanel from './components/PlayersPanel';
import TurnConsole from './components/TurnConsole';
import { useGameState } from './useGameState';

const Table = () => {
  const { table, actions } = useGameState();
  const { game } = table;

  if (!game) {
    return (
      <main className="grid h-screen place-items-center bg-stone-100 text-stone-600">
        {table.error ? `Backend unreachable: ${table.error}` : 'Loading game…'}
      </main>
    );
  }

  return (
    <main className="grid h-screen grid-cols-[1fr_1.6fr_1fr] grid-rows-1 gap-4 bg-stone-100 p-4 text-stone-900">
      <PlayersPanel state={game.state} />
      <TurnConsole game={game} table={table} actions={actions} />
      <div className="grid min-h-0 grid-rows-2 gap-4">
        <EventLog log={game.log} players={game.state.players} />
        <BanterLog banter={game.banter} players={game.state.players} />
      </div>
    </main>
  );
};

export default Table;
