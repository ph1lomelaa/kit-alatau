'use client';

/**
 * Состояние авторизации кабинета и панели тренера.
 *
 * При загрузке приложения access-токена в памяти нет — он тянется обменом
 * refresh-куки. Поэтому у контекста три состояния, а не два: «грузим»,
 * «вошёл», «не вошёл». Без первого экран моргает формой входа.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, setAccessToken } from './api';
import type { Me, TokenResponse } from './types';

interface AuthState {
  me: Me | null;
  status: 'loading' | 'authenticated' | 'anonymous';
  login: (phone: string, password: string) => Promise<void>;
  loginGoogle: (credential: string, phone?: string, consent?: boolean) => Promise<void>;
  register: (data: RegisterData) => Promise<void>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
}

export interface RegisterData {
  full_name: string;
  phone: string;
  password: string;
  email?: string;
  birth_date?: string;
  consent: boolean;
  /** Дисциплина и пояс, с которым человек пришёл (засчитывается сразу, тренер может поправить). */
  discipline_code?: string;
  belt_code?: string;
  stripes?: number;
  belt_since?: string;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [status, setStatus] = useState<AuthState['status']>('loading');

  const loadMe = useCallback(async () => {
    try {
      setMe(await api<Me>('/auth/me'));
      setStatus('authenticated');
    } catch {
      setMe(null);
      setStatus('anonymous');
    }
  }, []);

  useEffect(() => {
    // Токена в памяти нет, но кука могла пережить перезагрузку —
    // пробуем обменять её на access прежде, чем показывать вход.
    (async () => {
      try {
        const { access_token } = await api<TokenResponse>('/auth/refresh', {
          method: 'POST',
          skipRefresh: true,
        });
        setAccessToken(access_token);
        await loadMe();
      } catch {
        setStatus('anonymous');
      }
    })();
  }, [loadMe]);

  const login = useCallback(
    async (phone: string, password: string) => {
      const { access_token } = await api<TokenResponse>('/auth/login', {
        method: 'POST',
        body: { phone, password },
        skipRefresh: true,
      });
      setAccessToken(access_token);
      await loadMe();
    },
    [loadMe],
  );

  const register = useCallback(
    async (data: RegisterData) => {
      const { access_token } = await api<TokenResponse>('/auth/register', {
        method: 'POST',
        body: data,
        skipRefresh: true,
      });
      setAccessToken(access_token);
      await loadMe();
    },
    [loadMe],
  );

  const loginGoogle = useCallback(async (credential: string, phone?: string, consent?: boolean) => {
    const { access_token } = await api<TokenResponse>('/auth/google', {
      method: 'POST', body: { credential, phone, consent }, skipRefresh: true,
    });
    setAccessToken(access_token);
    await loadMe();
  }, [loadMe]);

  const logout = useCallback(async () => {
    try {
      await api('/auth/logout', { method: 'POST', skipRefresh: true });
    } finally {
      setAccessToken(null);
      setMe(null);
      setStatus('anonymous');
    }
  }, []);

  const value = useMemo<AuthState>(
    () => ({ me, status, login, loginGoogle, register, logout, refreshMe: loadMe }),
    [me, status, login, loginGoogle, register, logout, loadMe],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth вызван вне AuthProvider');
  return ctx;
}
