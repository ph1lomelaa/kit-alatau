'use client';

import { useCallback, useEffect, useState } from 'react';
import { api } from './api';

/**
 * Данные кабинета с кэшем на время сессии вкладки.
 *
 * При переходе между вкладками экран сразу рисуется из кэша и тихо
 * обновляется — без скелетонов на каждое нажатие нижнего меню.
 */
const cache = new Map<string, unknown>();

export function clearApiCache() {
  cache.clear();
}

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | undefined>(() => (path ? (cache.get(path) as T) : undefined));
  const [error, setError] = useState(false);

  const load = useCallback(async () => {
    if (!path) return;
    try {
      const value = await api<T>(path);
      cache.set(path, value);
      setData(value);
      setError(false);
    } catch {
      setError(true);
    }
  }, [path]);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, error, reload: load, loading: data === undefined && !error };
}
