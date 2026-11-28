'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import k from './kit.module.css';

export { k };

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(' ');
}

/** Экран кабинета: одна колонка шириной телефона, на компьютере по центру. */
export function View({ children }: { children: React.ReactNode }) {
  return <div className={k.view}>{children}</div>;
}

export function Head({ title, sub, right }: { title: string; sub?: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className={k.head}>
      <div>
        <h1 className={k.h1}>{title}</h1>
        {sub && <p className={k.sub}>{sub}</p>}
      </div>
      {right}
    </div>
  );
}

export function Back({ label = 'Назад', href }: { label?: string; href?: string }) {
  const router = useRouter();
  return (
    <button
      type="button"
      className={k.back}
      onClick={() => (href ? router.push(href) : router.back())}
    >
      ‹ {label}
    </button>
  );
}

export function Block({ title, action, children }: { title?: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className={k.block}>
      {(title || action) && (
        <div className={k.blockH}>
          {title && <h2 className={k.h2}>{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

type Tone = 'default' | 'ok' | 'warn' | 'bad' | 'acc';
const TONE: Record<Tone, string | undefined> = {
  default: undefined,
  ok: k.tagOk,
  warn: k.tagWarn,
  bad: k.tagBad,
  acc: k.tagAcc,
};
export function Tag({ tone = 'default', children }: { tone?: Tone; children: React.ReactNode }) {
  return <span className={cx(k.tag, TONE[tone])}>{children}</span>;
}

/** Строка списка: заголовок, подпись, справа метка или стрелка. Ссылка — если есть href. */
export function Row({
  lead,
  title,
  sub,
  end,
  href,
  onClick,
}: {
  lead?: React.ReactNode;
  title: React.ReactNode;
  sub?: React.ReactNode;
  end?: React.ReactNode;
  href?: string;
  onClick?: () => void;
}) {
  const body = (
    <>
      {lead}
      <span style={{ display: 'grid', gap: 2, minWidth: 0 }}>
        <span className={k.rowT}>{title}</span>
        {sub && <span className={k.rowS}>{sub}</span>}
      </span>
      {end ?? (href || onClick ? <span className={k.chev} aria-hidden>›</span> : <span />)}
    </>
  );
  const cls = cx(k.row, !lead && k.rowNoLead);
  if (href) return <Link href={href} className={cls}>{body}</Link>;
  if (onClick) return <button type="button" className={cls} onClick={onClick}>{body}</button>;
  return <div className={cls}>{body}</div>;
}

/**
 * Кольцо прогресса. При появлении дуга растёт от нуля —
 * анимация из прототипа, отключается при «уменьшить движение».
 */
export function Ring({ pct, size, label }: { pct: number; size: number; label?: string }) {
  const st = size > 150 ? 14 : 10;
  const r = size / 2 - st / 2 - 2;
  const c = 2 * Math.PI * r;
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(pct));
    return () => cancelAnimationFrame(id);
  }, [pct]);
  return (
    <div className={k.ring} role="img" aria-label={`${pct}% ${label ?? ''}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth={st} />
        <circle
          className={k.ringArc}
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--accent)"
          strokeWidth={st}
          strokeLinecap="round"
          strokeDasharray={`${((c * shown) / 100).toFixed(1)} ${c.toFixed(1)}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className={k.ringC}>
        <span className={k.num} style={{ fontSize: Math.round(size / 3.6) }}>{pct}%</span>
        {label && <span className={k.tiny}>{label}</span>}
      </div>
    </div>
  );
}

/** Число, которое «набегает» от нуля за 0.8 с. */
export function CountUp({ value, decimals = 0 }: { value: number; decimals?: number }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setN(value);
      return;
    }
    const t0 = performance.now();
    let id = 0;
    const step = (t: number) => {
      const p = Math.min(1, (t - t0) / 800);
      setN(value * (1 - Math.pow(1 - p, 3)));
      if (p < 1) id = requestAnimationFrame(step);
    };
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  }, [value]);
  return <>{n.toLocaleString('ru-RU', { maximumFractionDigits: decimals, minimumFractionDigits: 0 })}</>;
}

export function Skeleton({ h = 20, w = '100%' }: { h?: number; w?: number | string }) {
  return <span className={k.skel} style={{ height: h, width: w }} aria-hidden />;
}

/** Пустое состояние: что здесь будет и почему пока пусто. Не «ноль», а «нет данных». */
export function Empty({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className={k.empty}>
      <h3 className={k.h3}>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function Sheet({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    ref.current?.focus();
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open) return null;
  // Портал в корень кабинета: анимация экрана создаёт слой наложения,
  // и без портала шторка оказывалась под нижним меню.
  const root = document.querySelector('[data-app]') ?? document.body;
  return createPortal(
    <div className={k.ov} onClick={onClose}>
      <div
        ref={ref}
        className={k.sheet}
        role="dialog"
        aria-modal="true"
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
      >
        <span className={k.grab} aria-hidden />
        {children}
      </div>
    </div>,
    root,
  );
}

const ToastCtx = createContext<(msg: string) => void>(() => {});

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [msg, setMsg] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const show = useCallback((m: string) => {
    setMsg(m);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setMsg(null), 2600);
  }, []);
  return (
    <ToastCtx.Provider value={show}>
      {children}
      {msg && (
        <div className={k.toast} role="status">
          {msg}
        </div>
      )}
    </ToastCtx.Provider>
  );
}

export const useToast = () => useContext(ToastCtx);
