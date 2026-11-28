'use client';

import { GoogleSignIn } from './GoogleSignIn';
import { useState } from 'react';
import { ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { k } from './kit';
import { RegisterFlow } from './RegisterFlow';
import s from './shell.module.css';
import f from './auth.module.css';

/**
 * Вход и регистрация.
 *
 * Пока статус `loading`, форму не показываем: access-токена в памяти после
 * перезагрузки нет, он тянется обменом refresh-куки, и без этой паузы
 * вошедший пользователь на долю секунды видит форму входа.
 */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const { status, login } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  if (status === 'loading') {
    return (
      <div className={s.center}>
        <p className={s.muted}>Загрузка…</p>
      </div>
    );
  }

  if (status === 'authenticated') return <>{children}</>;

  if (mode === 'register') {
    return (
      <div className={s.center}>
        <RegisterFlow onLogin={() => setMode('login')} />
      </div>
    );
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    setFieldErrors({});

    try {
      await login(String(data.get('phone')), String(data.get('password')));
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.message);
        setFieldErrors(e.fields ?? {});
      } else {
        setError('Сервер недоступен. Попробуйте позже');
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={s.center}>
      <div className={f.card}>
        <span className={f.brand}>KTT</span>
        <h1 className={f.title}>Вход</h1>
        <p className={f.sub}>Кабинет Kazakhstan Top Team</p>

        <GoogleSignIn />

        <form className={f.form} onSubmit={onSubmit} noValidate>
          <Field
            name="phone"
            label="Телефон"
            type="tel"
            autoComplete="tel"
            placeholder="+7 777 000 00 00"
            error={fieldErrors.phone}
            required
          />

          <Field
            name="password"
            label="Пароль"
            type="password"
            autoComplete="current-password"
            error={fieldErrors.password}
            required
          />

          {error && (
            <p className={f.error} role="alert">
              {error}
            </p>
          )}

          <button type="submit" className={k.btn} disabled={busy}>
            {busy ? 'Минуту…' : 'Войти'}
          </button>
        </form>

        <button
          type="button"
          className={f.switch}
          onClick={() => {
            setMode('register');
            setError(null);
            setFieldErrors({});
          }}
          disabled={busy}
        >
          Ещё нет аккаунта — зарегистрироваться
        </button>
      </div>
    </div>
  );
}

function Field({
  name,
  label,
  hint,
  error,
  ...rest
}: {
  name: string;
  label: string;
  hint?: string;
  error?: string;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className={f.field}>
      <label className={f.label} htmlFor={`f-${name}`}>
        {label}
      </label>
      <input
        id={`f-${name}`}
        name={name}
        className={`${f.input} ${error ? f.invalid : ''}`}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `e-${name}` : hint ? `h-${name}` : undefined}
        {...rest}
      />
      {error ? (
        <span id={`e-${name}`} className={f.error}>
          {error}
        </span>
      ) : (
        hint && (
          <span id={`h-${name}`} className={f.hint}>
            {hint}
          </span>
        )
      )}
    </div>
  );
}
