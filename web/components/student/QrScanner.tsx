'use client';

import { useEffect, useRef, useState } from 'react';
import s from '@/app/app/checkin/checkin.module.css';

type Detector = { detect: (src: CanvasImageSource) => Promise<{ rawValue: string }[]> };
declare global {
  interface Window {
    BarcodeDetector?: new (opts: { formats: string[] }) => Detector;
  }
}

/** Из содержимого QR достаём токен: это ссылка …/app/checkin?t=ТОКЕН. */
export function tokenFrom(text: string): string | null {
  try {
    const t = new URL(text).searchParams.get('t');
    if (t) return t;
  } catch {
    /* не ссылка */
  }
  return /^[\w-]{10,128}$/.test(text) ? text : null;
}

/**
 * Видоискатель с камерой. Камера в браузере открывается только по HTTPS
 * (или на localhost) — иначе показываем подсказку: тот же QR можно
 * отсканировать обычной камерой телефона, ссылка откроет этот экран сама.
 */
export function QrScanner({ onToken, paused }: { onToken: (token: string) => void; paused?: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<'idle' | 'starting' | 'live' | 'insecure' | 'denied' | 'nocam'>('idle');
  // Камера живёт, пока started = true. Смена state и нового onToken её не перезапускают.
  const [started, setStarted] = useState(false);
  const found = useRef(false);
  const cb = useRef(onToken);
  cb.current = onToken;

  useEffect(() => {
    if (!started) return;
    let stream: MediaStream | null = null;
    let raf = 0;
    let stopped = false;
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { willReadFrequently: true });

    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
      } catch (e) {
        setState((e as DOMException).name === 'NotAllowedError' ? 'denied' : 'nocam');
        return;
      }
      if (stopped || !video.current) return;
      video.current.srcObject = stream;
      await video.current.play().catch(() => {});
      setState('live');

      const native = window.BarcodeDetector ? new window.BarcodeDetector({ formats: ['qr_code'] }) : null;
      const jsQR = native ? null : (await import('jsqr')).default;
      let last = 0;

      const tick = async (t: number) => {
        if (stopped) return;
        raf = requestAnimationFrame(tick);
        const v = video.current;
        if (!v || v.readyState < 2 || t - last < 180 || found.current) return;
        last = t;
        let text: string | null = null;
        if (native) {
          const codes = await native.detect(v).catch(() => []);
          text = codes[0]?.rawValue ?? null;
        } else if (jsQR && ctx) {
          const w = Math.min(640, v.videoWidth);
          const h = Math.round((v.videoHeight / v.videoWidth) * w);
          canvas.width = w;
          canvas.height = h;
          ctx.drawImage(v, 0, 0, w, h);
          text = jsQR(ctx.getImageData(0, 0, w, h).data, w, h, { inversionAttempts: 'dontInvert' })?.data ?? null;
        }
        const token = text ? tokenFrom(text) : null;
        if (token) {
          found.current = true;
          cb.current(token);
        }
      };
      raf = requestAnimationFrame(tick);
    })();

    return () => {
      stopped = true;
      cancelAnimationFrame(raf);
      stream?.getTracks().forEach((tr) => tr.stop());
    };
  }, [started]);

  // Новый скан разрешаем, когда экран снова активен (после ошибки «код устарел»).
  useEffect(() => {
    if (!paused) found.current = false;
  }, [paused]);

  function start() {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      setState('insecure');
      return;
    }
    setState('starting');
    setStarted(true);
  }

  const hint =
    state === 'insecure'
      ? 'Откройте обычную камеру телефона и наведите на QR у тренера — ссылка откроется сама и отметит вас'
      : state === 'denied'
        ? 'Доступ к камере запрещён. Разрешите его в настройках браузера или отсканируйте QR обычной камерой'
        : state === 'nocam'
          ? 'Камера не найдена. Отсканируйте QR обычной камерой телефона'
          : state === 'live'
            ? 'Наведите на QR-код у тренера'
            : 'Нажмите, чтобы включить камеру';

  return (
    <button type="button" className={s.scan} onClick={state === 'idle' ? start : undefined} aria-label="Сканер QR-кода">
      <video ref={video} className={s.video} playsInline muted hidden={state !== 'live'} />
      <span className={s.frame} aria-hidden>
        <b />
        <b />
        <b />
        <b />
      </span>
      {state === 'live' && <span className={s.laser} aria-hidden />}
      <span className={s.hint}>{hint}</span>
    </button>
  );
}
