import s from './Belt.module.css';

/**
 * Пояс с полосками.
 *
 * Цвет берётся из справочника `belt_ranks`, а не из палитры акцента:
 * пояса — отдельная смысловая шкала, и от брендинга клуба она не зависит.
 */
export function Belt({
  name,
  colorHex,
  stripes = 0,
  maxStripes = 4,
}: {
  name: string;
  colorHex: string;
  stripes?: number;
  maxStripes?: number;
}) {
  const isBlack = ['#18181b', '#111111'].includes(colorHex.toLowerCase());

  return (
    <span className={s.belt}>
      <span
        className={`${s.bar} ${isBlack ? s.black : ''}`}
        style={{ background: colorHex }}
        aria-hidden
      />
      <span className={s.name}>{name}</span>
      {maxStripes > 0 && (
        <span className={s.stripes} aria-label={`${stripes} из ${maxStripes} полосок`}>
          {Array.from({ length: maxStripes }, (_, i) => (
            <span key={i} className={`${s.stripe} ${i < stripes ? '' : s.stripeEmpty}`} />
          ))}
        </span>
      )}
    </span>
  );
}

/** Цвета линейки взрослых — из токенов; детские и «уровни» грэпплинга — из справочника. */
const BELT_TOKEN: Record<string, string> = {
  white: 'var(--belt-white)',
  blue: 'var(--belt-blue)',
  purple: 'var(--belt-purple)',
  brown: 'var(--belt-brown)',
  black: 'var(--belt-black)',
};

/** Светлые пояса теряются на белом фоне — им нужна обводка. */
function isLight(hex: string): boolean {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex);
  if (!m) return false;
  const n = parseInt(m[1], 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  return 0.299 * r + 0.587 * g + 0.114 * b > 200;
}

/**
 * Пояс как настоящий: полоса цвета, у конца — нашивка (у чёрного красная),
 * на нашивке — страйпы. Используется в кабинете: на главной, в «Пути», в профиле.
 */
export function BeltBar({
  code,
  colorHex,
  name,
  stripes = 0,
  maxStripes = 4,
  size = 'md',
}: {
  code: string;
  colorHex: string;
  name: string;
  stripes?: number;
  /** 0 — уровень без страйпов (грэпплинг): рисуем полосу без нашивки. */
  maxStripes?: number;
  size?: 'xs' | 'md' | 'lg';
}) {
  const black = code === 'black';
  return (
    <span
      role="img"
      aria-label={maxStripes > 0 ? `${name} пояс, страйпов: ${stripes}` : `Уровень ${name}`}
      className={[s.real, s[size], isLight(colorHex) ? s.light : ''].join(' ')}
      style={{ '--c': BELT_TOKEN[code] ?? colorHex } as React.CSSProperties}
    >
      {maxStripes > 0 && (
        <span className={`${s.patch} ${black ? s.patchRed : ''}`}>
          {Array.from({ length: stripes }, (_, i) => (
            <i key={i} />
          ))}
        </span>
      )}
    </span>
  );
}
