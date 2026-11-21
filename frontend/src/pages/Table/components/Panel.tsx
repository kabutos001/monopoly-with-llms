import type { FC, ReactNode, Ref } from 'react';

interface PanelProperties {
  title: ReactNode;
  children: ReactNode;
  bodyRef?: Ref<HTMLDivElement>;
}

const Panel: FC<PanelProperties> = ({ title, children, bodyRef }) => (
  <section className="flex min-h-0 flex-col rounded-lg border border-stone-300 bg-white shadow-sm">
    <h2 className="border-b border-stone-200 px-4 py-2 text-xs font-semibold tracking-widest text-stone-500 uppercase">
      {title}
    </h2>
    <div ref={bodyRef} className="min-h-0 flex-1 overflow-y-auto p-4">
      {children}
    </div>
  </section>
);

export default Panel;
