import BanterLog from './components/BanterLog';
import Divider from './components/Divider';
import EventLog from './components/EventLog';
import JunctionHandle from './components/JunctionHandle';
import PlayersPanel from './components/PlayersPanel';
import TurnConsole from './components/TurnConsole';
import { useGameState } from './useGameState';
import { useLayout } from './useLayout';

const Table = () => {
  const { table, actions } = useGameState();
  const { layout, setLeft, setRight, setTop } = useLayout();
  const { game } = table;

  if (!game) {
    return (
      <main className="grid h-screen place-items-center bg-stone-100 text-stone-600">
        {table.error ? `Backend unreachable: ${table.error}` : 'Loading game…'}
      </main>
    );
  }

  const middle = 100 - layout.left - layout.right;

  return (
    <main
      className="grid h-screen grid-rows-1 bg-stone-100 p-4 text-stone-900"
      // Dynamic pane sizes can't be Tailwind classes.
      style={{
        gridTemplateColumns: `minmax(0, ${layout.left}fr) auto minmax(0, ${middle}fr) auto minmax(0, ${layout.right}fr)`,
      }}
    >
      <PlayersPanel state={game.state} />
      <Divider axis="x" onDrag={setLeft} />
      <TurnConsole game={game} table={table} actions={actions} />
      <Divider axis="x" onDrag={setRight}>
        <JunctionHandle
          top={layout.top}
          onDrag={(x, y) => {
            setRight(x);
            setTop(y);
          }}
        />
      </Divider>
      <div
        className="grid min-h-0"
        style={{
          gridTemplateRows: `minmax(0, ${layout.top}fr) auto minmax(0, ${100 - layout.top}fr)`,
        }}
      >
        <EventLog log={game.log} players={game.state.players} onUndoTo={actions.undoTo} />
        <Divider axis="y" onDrag={setTop} />
        <BanterLog banter={game.banter} players={game.state.players} />
      </div>
    </main>
  );
};

export default Table;
