import { useCallback, useEffect, useState } from "react";

export type Async<T> =
  | { state: "loading" }
  | { state: "error"; message: string; retry: () => void }
  | { state: "ready"; data: T; reload: () => void };

/** Runs `load` when `key` changes. A slower, older answer never overwrites a newer one. */
export function useAsync<T>(load: () => Promise<T>, key: string): Async<T> {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string } | null>(null);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const runKey = `${key}#${attempt}`;

  useEffect(() => {
    let current = true;
    load().then(
      (data) => current && setResult({ key: runKey, data }),
      (error: Error) => current && setResult({ key: runKey, error: error.message }),
    );
    return () => {
      current = false;
    };
  }, [runKey]);

  if (!result || result.key !== runKey) return { state: "loading" };
  if (result.error !== undefined) return { state: "error", message: result.error, retry };
  return { state: "ready", data: result.data as T, reload: retry };
}
