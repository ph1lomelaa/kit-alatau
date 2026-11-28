'use client';

/**
 * Форма заявки — единственное место, где посетитель без аккаунта пишет в БД.
 * Заявка падает в `leads` и дальше живёт на доске «новый → созвон → пробное → купил».
 */

import { useState } from 'react';
import { ApiError, api } from '@/lib/api';
import { Button } from '@/components/ui';
import s from './LeadForm.module.css';

const INTERESTS = ['BJJ — взрослые', 'BJJ — дети', 'Грэпплинг — взрослые', 'Грэпплинг — дети'];

export function LeadForm({ source = 'site' }: { source?: string }) {
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);

    setSending(true);
    setError(null);
    setFieldErrors({});

    try {
      await api('/public/leads', {
        method: 'POST',
        body: {
          name: String(form.get('name') ?? ''),
          phone: String(form.get('phone') ?? ''),
          interest: String(form.get('interest') ?? '') || null,
          comment: String(form.get('comment') ?? '') || null,
          source,
        },
        skipRefresh: true,
      });
      setDone(true);
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.message);
        setFieldErrors(e.fields ?? {});
      } else {
        setError('Не удалось отправить. Позвоните нам — так быстрее');
      }
    } finally {
      setSending(false);
    }
  }

  if (done) {
    return (
      <div className={s.success} role="status">
        <p className={s.successTitle}>Заявка принята</p>
        <p>Тренер перезвонит в течение дня и подберёт группу по возрасту и уровню.</p>
      </div>
    );
  }

  return (
    <form className={s.form} onSubmit={onSubmit} noValidate>
      <div className={s.field}>
        <label className={s.label} htmlFor="lead-name">
          Имя
        </label>
        <input
          id="lead-name"
          name="name"
          required
          autoComplete="name"
          className={`${s.input} ${fieldErrors.name ? s.invalid : ''}`}
          aria-invalid={Boolean(fieldErrors.name)}
        />
        {fieldErrors.name && <span className={s.error}>{fieldErrors.name}</span>}
      </div>

      <div className={s.field}>
        <label className={s.label} htmlFor="lead-phone">
          Телефон
        </label>
        <input
          id="lead-phone"
          name="phone"
          type="tel"
          required
          inputMode="tel"
          autoComplete="tel"
          placeholder="+7 777 000 00 00"
          className={`${s.input} ${fieldErrors.phone ? s.invalid : ''}`}
          aria-invalid={Boolean(fieldErrors.phone)}
        />
        {fieldErrors.phone && <span className={s.error}>{fieldErrors.phone}</span>}
      </div>

      <div className={s.field}>
        <label className={s.label} htmlFor="lead-interest">
          Направление
        </label>
        <select id="lead-interest" name="interest" className={s.select} defaultValue={INTERESTS[0]}>
          {INTERESTS.map((i) => (
            <option key={i} value={i}>
              {i}
            </option>
          ))}
        </select>
      </div>

      <div className={s.field}>
        <label className={s.label} htmlFor="lead-comment">
          Комментарий <span style={{ textTransform: 'none' }}>— необязательно</span>
        </label>
        <textarea id="lead-comment" name="comment" className={s.textarea} maxLength={1000} />
      </div>

      <label className={s.consent}>
        <input type="checkbox" required name="consent" />
        <span>
          Согласен на обработку персональных данных для связи по заявке.
        </span>
      </label>

      {error && (
        <p className={s.error} role="alert">
          {error}
        </p>
      )}

      <Button type="submit" size="large" full disabled={sending}>
        {sending ? 'Отправляем…' : 'Записаться на пробную'}
      </Button>
    </form>
  );
}
