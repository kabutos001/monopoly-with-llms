import { useEffect, useRef } from 'react';

/** Returns a ref for a scroll container that jumps to the bottom whenever `key` changes. */
export function useScrollToBottom<T extends HTMLElement>(key: unknown) {
  const ref = useRef<T>(null);

  useEffect(() => {
    ref.current?.scrollTo({ top: ref.current.scrollHeight });
  }, [key]);

  return ref;
}
