'use client';

import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { QrScanner } from '@/components/student/QrScanner';
import { cx, Empty, Head, k, Skeleton, Tag, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { clubTime } from '@/lib/format';
import type { CheckinResult, CurrentSession, Participation } from '@/lib/types';
import { clearApiCache, useApi } from '@/lib/useApi';
import s from './checkin.module.css';

/**
 * Чек-ин. QR у тренера — ссылка …/app/checkin?t=ТОКЕН: её можно отсканировать
 * и сканером здесь, и обычной камерой телефона — тогда страница откроется
 * с токеном и отметит сама. Так отметка работает и без HTTPS.
 */
export default function CheckinPage() {
  const toast = useToast();
  const current = useApi<CurrentSession>('/checkin/current');
  const [observer, setObserver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<CheckinResult | null>(null);
  const fromLink = useRef(false);

  const submit = useCallback(
    async (token: string, participation: Participation) => {
      setBusy(true);
      try {
        const r = await api<CheckinResult>('/checkin', { method: 'POST', body: { token, participation } });
        clearApiCache();
        setResult(r);
        void current.reload();
      } catch (e) {
        toast(e instanceof ApiError ? e.message : 'Нет связи. Попробуйте ещё раз');
      } finally {
        setBusy(false);
      }
    },
    [toast, current],
  );

  // Открыли по ссылке из QR обычной камерой — отмечаем сразу и убираем токен из адреса.
  useEffect(() => {
    if (fromLink.current) return;
    const t = new URLSearchParams(window.location.search).get('t');
    if (!t) return;
    fromLink.current = true;
    window.history.replaceState(null, '', '/app/checkin');
    void submit(t, 'training');
  }, [submit]);

  async function askTrainer() {
    if (!current.data?.session) return;
    setBusy(true);
    try {
      await api('/checkin/request', {
        method: 'POST',
        body: { session_id: current.data.session.id, participation: observer ? 'observer' : 'training' },
      });
      await current.reload();
      toast('Запрос отправлен — тренер подтвердит');
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Нет связи. Попробуйте ещё раз');
    } finally {
      setBusy(false);
    }
  }

  const c = current.data;
  const session = c?.session;

  return (
    <View>
      <Head
        title="Чек-ин"
        sub={session ? `${session.group_name} · ${clubTime(session.starts_at)}–${clubTime(session.ends_at)}` : undefined}
      />

      {current.loading ? (
        <Skeleton h={420} />
      ) : !session ? (
        <Empty title="Сегодня тренировок нет" action={<Link href="/app/schedule" className={k.link}>Расписание ›</Link>}>
          Отметка откроется за 30 минут до начала вашей тренировки.
        </Empty>
      ) : c.attendance ? (
        <div className={cx(k.card, k.cardAcc, s.done)}>
          <span className={k.cap}>Вы отмечены</span>
          <span className={k.num} style={{ fontSize: 44, color: 'var(--accent-strong)' }}>{clubTime(c.attendance.checked_in_at)}</span>
          <span style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {c.attendance.participation === 'observer' && <Tag>наблюдаю</Tag>}
            {c.attendance.is_late && <Tag tone="warn">опоздание</Tag>}
            {c.attendance.method !== 'qr' && <Tag>отметил тренер</Tag>}
          </span>
          <p className={cx(k.small, k.muted)}>Хорошей тренировки! Отметка уже в вашем «Пути».</p>
        </div>
      ) : c.request === 'pending' ? (
        <div className={cx(k.card, s.done)}>
          <span className={k.h3}>Ждём тренера</span>
          <p className={cx(k.small, k.muted)}>Вы попросили отметить вас без камеры. Тренер подтвердит на своём экране.</p>
        </div>
      ) : !c.can_check_in ? (
        <Empty title={`Отметка откроется в ${c.opens_at ? clubTime(c.opens_at) : '—'}`}>
          За 30 минут до начала. Приходите — QR будет на экране у тренера.
        </Empty>
      ) : (
        <>
          <QrScanner onToken={(t) => void submit(t, observer ? 'observer' : 'training')} paused={busy} />
          <label className={k.check} style={{ alignItems: 'center' }}>
            <button
              type="button"
              role="switch"
              aria-checked={observer}
              aria-label="Наблюдаю — травма"
              className={k.switch}
              onClick={() => setObserver(!observer)}
            />
            <span>
              <b style={{ color: 'var(--text)' }}>Наблюдаю — травма</b>
              <br />
              Серия не прервётся, часы на татами не засчитаются
            </span>
          </label>
          {c.request === 'rejected' && <p className={k.error}>Тренер не подтвердил прошлый запрос — отсканируйте QR.</p>}
          <button type="button" className={cx(k.btn, k.btnSec)} disabled={busy} onClick={askTrainer}>
            Я пришёл — камера не работает
          </button>
        </>
      )}

      {result && <Success result={result} onClose={() => setResult(null)} />}
    </View>
  );
}

function Success({ result, onClose }: { result: CheckinResult; onClose: () => void }) {
  const root = document.querySelector('[data-app]') ?? document.body;
  const a = result.attendance;
  return createPortal(
    <div className={s.success} role="status">
      <svg viewBox="0 0 112 112" fill="none" aria-hidden>
        <circle cx="56" cy="56" r="52" stroke="#fff" strokeWidth="6" opacity="0.35" />
        <path d="M34 58l15 15 30-32" stroke="#fff" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <p className={s.successTitle}>{result.already ? 'Вы уже отмечены' : 'Вы отмечены'}</p>
      <p>
        {result.session.group_name} · {clubTime(a.checked_in_at)}
        {a.is_late ? ' · опоздание' : ''}
        {a.participation === 'observer' ? ' · наблюдаю' : ''}
      </p>
      {result.has_debt && <p className={s.successNote}>Абонемент истёк — оплатите на ресепшене</p>}
      <button type="button" className={s.successBtn} onClick={onClose}>
        Готово
      </button>
    </div>,
    root,
  );
}
