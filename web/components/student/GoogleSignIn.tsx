'use client';

import Script from 'next/script';
import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui';
import f from './auth.module.css';

type GoogleIdentity = {
  initialize: (options: { client_id: string; nonce: string; callback: (result: { credential: string }) => void }) => void;
  renderButton: (element: HTMLElement, options: { theme: string; size: string; text: string }) => void;
};

export function GoogleSignIn() {
  const { loginGoogle } = useAuth();
  const target = useRef<HTMLDivElement>(null);
  const [config, setConfig] = useState<{ client_id: string; nonce: string } | null>(null);
  const [ready, setReady] = useState(false);
  const [credential, setCredential] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api<{ client_id: string; nonce: string }>('/auth/google/config', { skipRefresh: true })
      .then(value => { if (active) setConfig(value); })
      .catch(() => { /* Ordinary login remains available when config cannot load. */ });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!ready || !config?.client_id || !target.current) return;
    const google = (window as unknown as { google?: { accounts: { id: GoogleIdentity } } }).google;
    if (!google) return;
    google.accounts.id.initialize({
      client_id: config.client_id, nonce: config.nonce,
      callback: async ({ credential: token }) => {
        setError('');
        setBusy(true);
        try { await loginGoogle(token); }
        catch (e) {
          if (e instanceof ApiError && e.status === 428) setCredential(token);
          else setError(e instanceof Error ? e.message : 'Не удалось войти через Google');
        } finally { setBusy(false); }
      },
    });
    target.current.replaceChildren();
    google.accounts.id.renderButton(target.current, { theme: 'outline', size: 'large', text: 'continue_with' });
  }, [ready, config, loginGoogle]);

  if (!config?.client_id) return null;
  return (
    <div className={f.google} aria-busy={busy}>
      <Script src="https://accounts.google.com/gsi/client" onReady={() => setReady(true)}
        onError={() => setError('Не удалось загрузить Google. Используйте вход по телефону.')} />
      <div ref={target} hidden={Boolean(credential) || busy} />
      {busy && <p role="status">Входим…</p>}
      {credential && (
        <form className={f.form} onSubmit={async event => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          setBusy(true); setError('');
          try { await loginGoogle(credential, String(data.get('phone')), data.get('consent') === 'on'); }
          catch (e) { setError(e instanceof Error ? e.message : 'Не удалось зарегистрироваться'); }
          finally { setBusy(false); }
        }}>
          <p className={f.sub}>Завершите регистрацию: укажите телефон для связи с клубом.</p>
          <label className={f.field}>
            <span className={f.label}>Телефон</span>
            <input className={f.input} name="phone" type="tel" autoComplete="tel" placeholder="+7 777 000 00 00" required />
          </label>
          <label className={f.consent}>
            <input type="checkbox" name="consent" required />
            <span>Согласен на <a href="/privacy" target="_blank" rel="noreferrer">обработку персональных данных</a></span>
          </label>
          <Button type="submit" full disabled={busy}>Завершить регистрацию</Button>
          <button type="button" className={f.switch} disabled={busy} onClick={() => { setCredential(null); setError(''); }}>Отмена</button>
        </form>
      )}
      {error && <p className={f.error} role="alert">{error}</p>}
      <p className={f.sub}>или по телефону и паролю</p>
    </div>
  );
}
