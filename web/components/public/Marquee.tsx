import s from './Marquee.module.css';

/**
 * Бегущая строка.
 *
 * Копия ленты дублируется в разметке: анимация сдвигает дорожку ровно
 * на половину её ширины, вторая копия встаёт на место первой, и шва не
 * видно. Для скринридера лента — декор, поэтому она целиком aria-hidden,
 * а смысл, если он есть, дублируется обычным текстом рядом.
 */
export function Marquee({
  items,
  size,
  duration = 32,
  outline,
  reverse,
  bare,
}: {
  items: string[];
  size?: string;
  duration?: number;
  outline?: boolean;
  reverse?: boolean;
  bare?: boolean;
}) {
  const group = (
    <div className={s.group}>
      {items.map((item, i) => (
        <span key={i} className={`${s.item} ${outline ? s.outline : ''}`}>
          {item}
          <span className={s.sep} aria-hidden>
            ✕
          </span>
        </span>
      ))}
    </div>
  );

  return (
    <div
      className={`${s.marquee} ${reverse ? s.reverse : ''} ${bare ? s.marqueeBare : ''}`}
      aria-hidden
      style={
        {
          '--marquee-duration': `${duration}s`,
          ...(size ? { '--marquee-size': size } : {}),
        } as React.CSSProperties
      }
    >
      <div className={s.track}>
        {group}
        {group}
      </div>
    </div>
  );
}
