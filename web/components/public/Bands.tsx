import { ButtonLink, Container } from '@/components/ui';
import s from './Bands.module.css';

/**
 * Призыв в два слова во весь экран — в референсе это разворот «FREE / TRIAL».
 * Второе слово контурное: объём без единой лишней детали.
 */
export function Shout({
  first,
  second,
  text,
  href,
  action,
  id,
}: {
  first: string;
  second: string;
  text?: string;
  href: string;
  action: string;
  id?: string;
}) {
  return (
    <section className={`${s.shout} inverted`} id={id}>
      <div className={s.shoutMedia} aria-hidden />
      <Container className={s.shoutInner}>
        <h2>
          <span className={s.shoutWord}>{first}</span>
          <span className={`${s.shoutWord} ${s.shoutWordOutline}`}>{second}</span>
        </h2>
        {text && <p className={s.shoutText}>{text}</p>}
        <div className={s.shoutActions}>
          <ButtonLink href={href} size="large">
            {action}
          </ButtonLink>
        </div>
      </Container>
    </section>
  );
}

/**
 * Программа как отдельный экран с фотографией во всю ширину.
 *
 * `photo` подставляется, когда появятся снимки зала; до тех пор блок
 * показывает фактуру из токенов — пустой слот честнее стокового кадра.
 */
export function ProgramBand({
  kicker,
  title,
  text,
  photo,
  href = '/#trial',
  action = 'Записаться на пробную',
}: {
  kicker: string;
  title: string;
  text: string;
  photo?: string;
  href?: string;
  action?: string;
}) {
  return (
    <section className={`${s.program} inverted`}>
      <div
        className={s.programMedia}
        style={photo ? ({ '--photo': `url(${photo})` } as React.CSSProperties) : undefined}
        aria-hidden
      />
      <div className={s.programScrim} aria-hidden />
      <Container className={s.programInner}>
        <span className={s.programKicker}>{kicker}</span>
        <h3 className={s.programTitle}>{title}</h3>
        <p className={s.programText}>{text}</p>
        <div className={s.programActions}>
          <ButtonLink href={href} variant="secondary">
            {action}
          </ButtonLink>
        </div>
      </Container>
    </section>
  );
}

/** Крупная строка вместо мелкого текста — так в референсе подан адрес. */
export function BigLine({ children }: { children: React.ReactNode }) {
  return <p className={s.bigline}>{children}</p>;
}

/**
 * Подпись клуба во всю ширину подвала.
 *
 * textLength + lengthAdjust растягивают надпись точно по ширине блока,
 * поэтому она упирается в оба края независимо от длины названия и ширины
 * экрана. viewBox задаёт пропорцию, высота считается сама.
 */
export function Wordmark({ text }: { text: string }) {
  return (
    <svg
      className={s.wordmark}
      viewBox="0 0 1000 150"
      preserveAspectRatio="xMidYMid meet"
      aria-hidden
      focusable="false"
    >
      <text
        className={s.wordmarkText}
        x="0"
        y="122"
        fontSize="160"
        textLength="1000"
        lengthAdjust="spacingAndGlyphs"
      >
        {text}
      </text>
    </svg>
  );
}
