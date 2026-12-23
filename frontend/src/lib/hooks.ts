import { useCallback, useEffect, useState } from "react";

/** Current hash route, e.g. "/requirements" (hash routing avoids server rewrite config). */
export function useRoute(): string {
  const read = () => window.location.hash.replace(/^#/, "") || "/";
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

/** Navigate to a hash route. */
export function navigate(path: string): void {
  window.location.hash = path;
}

/** Value that follows `value` after it has been stable for `delayMs` (limits request volume while typing). */
export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

/**
 * If the current page came back empty (e.g. its last row was just deleted), step back to the last
 * page that still has rows so the list and pager never dead-end (QA M-1).
 */
export function useClampOffset(
  page: { items: unknown[]; total: number; limit: number; offset: number } | null,
  offset: number,
  setOffset: (offset: number) => void,
): void {
  useEffect(() => {
    if (!page || page.offset !== offset || offset === 0 || page.items.length > 0) return;
    setOffset(Math.max(0, Math.floor((page.total - 1) / page.limit) * page.limit));
  }, [page, offset, setOffset]);
}

/** Async data loader with loading/error state and manual reload. */
export function useAsync<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  const run = useCallback(loader, deps); // loader identity is intentionally governed by `deps`

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    run()
      .then((result) => active && setData(result))
      .catch((err) => active && setError(err))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [run, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload };
}
