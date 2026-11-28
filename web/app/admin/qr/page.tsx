'use client';

import Link from 'next/link';
import QRCode from 'qrcode';
import { useEffect, useState } from 'react';
import { cx, Empty, Head, k, Skeleton, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { clubTime } from '@/lib/format';
import type { SessionDetail, SessionListItem } from '@/lib/types';
import { useApi } from '@/lib/useApi';
import q from './qr.module.css';

/**
 * QR для отметки. Код — ссылка …/app/checkin?t=ТОКЕН: ученик сканирует его
 * приложением или обычной камерой. Токен меняется каждые 20 секунд и живёт 40 —
 * скриншот из чата не сработает. Экран не гаснет, пока QR открыт.
 */
export default function AdminQr() {
  const sessions = useApi<SessionListItem[]>('/admin/sessions');
  const [picked, setPicked] = useState<string | null>(null);

  useEffect(() => {
    const s = new URLSearchParams(window.location.search).get('s');
    if (s) setPicked(s);
  }, []);

  const list = (sessions.data ?? []).filter((s) => s.status !== 'cancelled' && new Date(s.ends_at) > new Date());
  const auto = list.find((s) => s.is_now) ?? list[0];
  const id = picked ?? auto?.id ?? null;

  if (sessions.loading) {
    return (
      <View>
        <Skeleton h={34} w={200} />
        <Skeleton h={320} />
      </View>
    );
  }
  if (!id) {
    return (
      <View>
        <Head title="QR для отметки" />
        <Empty title="Сегодня больше нет занятий">QR появится в день тренировки — за 30 минут до начала.</Empty>
      </View>
    );
  }
  return <QrFor sessionId={id} others={list.filter((s) => s.id !== id)} onPick={setPicked} />;
}

function QrFor({ sessionId, others, onPick }: { sessionId: string; others: SessionListItem[]; onPick: (id: string) => void }) {
  const detail = useApi<SessionDetail>(`/admin/sessions/${sessionId}`);
  const [svg, setSvg] = useState<string | null>(null);
  const [left, setLeft] = useState(0);
  const [period, setPeriod] = useState(20);
  const [error, setError] = useState<string | null>(null);

  // Новый токен каждые rotate_sec секунд, обратный отсчёт — для кольца.
  useEffect(() => {
    let alive = true;
    let tick: ReturnType<typeof setInterval> | undefined;
    let next: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const t = await api<{ token: string; rotate_sec: number }>(`/admin/sessions/${sessionId}/token`, { method: 'POST' });
        if (!alive) return;
        const url = `${window.location.origin}/app/checkin?t=${encodeURIComponent(t.token)}`;
        setSvg(await QRCode.toString(url, { type: 'svg', margin: 1, errorCorrectionLevel: 'M', color: { dark: '#0F1214', light: '#FFFFFF' } }));
        setPeriod(t.rotate_sec);
        setLeft(t.rotate_sec);
        setError(null);
        clearInterval(tick);
        tick = setInterval(() => setLeft((x) => Math.max(0, x - 1)), 1000);
        next = setTimeout(load, t.rotate_sec * 1000);
      } catch (e) {
        if (!alive) return;
        setError(e instanceof ApiError ? e.message : 'Нет связи — пробуем снова');
        next = setTimeout(load, 5000);
      }
    };
    void load();
    return () => {
      alive = false;
      clearInterval(tick);
      clearTimeout(next);
    };
  }, [sessionId]);

  // Живой счётчик пришедших.
  useEffect(() => {
    const id = setInterval(() => void detail.reload(), 4000);
    return () => clearInterval(id);
  }, [detail.reload]); // eslint-disable-line react-hooks/exhaustive-deps

  // Экран не гаснет, пока открыт QR.
  useEffect(() => {
    let lock: { release: () => Promise<void> } | null = null;
    const nav = navigator as Navigator & { wakeLock?: { request: (t: 'screen') => Promise<{ release: () => Promise<void> }> } };
    nav.wakeLock?.request('screen').then((l) => (lock = l)).catch(() => {});
    return () => void lock?.release().catch(() => {});
  }, []);

  const d = detail.data;
  const present = d?.roster.filter((r) => r.attendance) ?? [];
  const expected = d?.roster.filter((r) => r.in_group).length ?? 0;
  const recent = [...present].sort((a, b) => b.attendance!.checked_in_at.localeCompare(a.attendance!.checked_in_at)).slice(0, 4);
  const r = 46;
  const c = 2 * Math.PI * r;

  return (
    <View>
      <Head
        title={d?.session.group_name ?? 'QR для отметки'}
        sub={d ? `${clubTime(d.session.starts_at)}–${clubTime(d.session.ends_at)} · наведите камеру телефона` : undefined}
      />

      <div className={q.qrBox}>
        {error ? (
          <p className={k.error}>{error}</p>
        ) : svg ? (
          <div className={q.qr} dangerouslySetInnerHTML={{ __html: svg }} role="img" aria-label="QR-код для отметки" />
        ) : (
          <Skeleton h={280} w={280} />
        )}
      </div>

      <div className={q.meta}>
        <span className={q.timer} aria-label={`Код обновится через ${left} с`}>
          <svg viewBox="0 0 100 100" width="44" height="44" aria-hidden>
            <circle cx="50" cy="50" r={r} fill="none" stroke="var(--border)" strokeWidth="8" />
            <circle
              cx="50"
              cy="50"
              r={r}
              fill="none"
              stroke="var(--accent)"
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={`${((c * left) / period).toFixed(1)} ${c.toFixed(1)}`}
              transform="rotate(-90 50 50)"
              style={{ transition: 'stroke-dasharray 1s linear' }}
            />
          </svg>
          <span>{left}</span>
        </span>
        <span>
          <b className={k.num} style={{ fontSize: 28 }}>
            {present.length}
          </b>
          <span className={k.muted}> из {expected} пришли</span>
        </span>
      </div>

      {typeof window !== 'undefined' && ['localhost', '127.0.0.1'].includes(window.location.hostname) && (
        <p className={k.error}>
          Панель открыта по адресу localhost — телефон ученика по такому QR не откроется. Откройте панель по адресу
          компьютера в Wi-Fi, например http://192.168.x.x:3000/admin/qr.
        </p>
      )}

      {recent.length > 0 && (
        <p className={cx(k.small, k.muted)}>
          Последние: {recent.map((x) => x.full_name.split(' ')[0]).join(', ')}
        </p>
      )}

      <Link href={`/admin/sessions/${sessionId}`} className={cx(k.btn, k.btnSec)}>
        Список и ручная отметка
        {d && d.requests.length > 0 ? ` · ${d.requests.length} ждут` : ''}
      </Link>

      {others.length > 0 && (
        <div className={k.chips}>
          {others.map((s) => (
            <button key={s.id} type="button" className={k.chip} onClick={() => onPick(s.id)}>
              {clubTime(s.starts_at)} {s.group_name}
            </button>
          ))}
        </div>
      )}
    </View>
  );
}
