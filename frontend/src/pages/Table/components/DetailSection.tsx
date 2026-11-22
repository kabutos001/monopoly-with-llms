import type { FC, ReactNode } from 'react';

interface DetailSectionProperties {
  title: string;
  children: ReactNode;
}

/** A titled block inside an expanded event-log line. */
const DetailSection: FC<DetailSectionProperties> = ({ title, children }) => (
  <div className="mt-1">
    <div className="text-[10px] font-semibold tracking-widest text-stone-400 uppercase">
      {title}
    </div>
    {children}
  </div>
);

export default DetailSection;
