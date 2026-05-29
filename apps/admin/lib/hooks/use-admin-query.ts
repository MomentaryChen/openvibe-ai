"use client";

import { useCallback, useEffect, useState } from "react";

import { AdminApiError } from "@/lib/api-client";

type UseAdminQueryResult<T> = {
  data: T | null;
  loading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
};

/**
 * Load admin API data with consistent loading and error state.
 */
export function useAdminQuery<T>(
  loader: () => Promise<T>,
  deps: unknown[] = [],
): UseAdminQueryResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refetch = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const result: T = await loader();
      setData(result);
    } catch (err) {
      const message: string =
        err instanceof AdminApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "載入失敗";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, [loader]);

  useEffect(() => {
    void refetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, loading, error, refetch };
}
