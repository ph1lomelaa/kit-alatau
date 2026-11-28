import Link from 'next/link';
import s from './ui.module.css';

type Div = React.HTMLAttributes<HTMLDivElement>;

function cx(...parts: (string | false | undefined)[]) {
  return parts.filter(Boolean).join(' ');
}

export function Container({ narrow, className, ...rest }: Div & { narrow?: boolean }) {
  return <div className={cx(s.container, narrow && s.containerNarrow, className)} {...rest} />;
}

export function Section({
  app,
  bordered,
  className,
  ...rest
}: React.HTMLAttributes<HTMLElement> & { app?: boolean; bordered?: boolean }) {
  return (
    <section
      className={cx(app ? s.sectionApp : s.section, bordered && s.sectionBordered, className)}
      {...rest}
    />
  );
}

export function Card({ className, ...rest }: Div) {
  return <div className={cx(s.card, className)} {...rest} />;
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost';

interface ButtonBase {
  variant?: ButtonVariant;
  size?: 'default' | 'large';
  full?: boolean;
}

export function Button({
  variant = 'primary',
  size = 'default',
  full,
  className,
  ...rest
}: ButtonBase & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={cx(s.button, s[variant], size === 'large' && s.large, full && s.full, className)}
      {...rest}
    />
  );
}

export function ButtonLink({
  variant = 'primary',
  size = 'default',
  full,
  className,
  href,
  ...rest
}: ButtonBase & React.ComponentProps<typeof Link>) {
  return (
    <Link
      href={href}
      className={cx(s.button, s[variant], size === 'large' && s.large, full && s.full, className)}
      {...rest}
    />
  );
}

/**
 * Статус всегда цвет + подпись: требование доступности из раздела 8.
 * Отдельного варианта «только точка» намеренно нет.
 */
export function Badge({
  tone = 'default',
  children,
}: {
  tone?: 'default' | 'ok' | 'warn' | 'danger' | 'info';
  children: React.ReactNode;
}) {
  const toneClass = {
    default: undefined,
    ok: s.toneOk,
    warn: s.toneWarn,
    danger: s.toneDanger,
    info: s.toneInfo,
  }[tone];

  return (
    <span className={cx(s.badge, toneClass)}>
      {tone !== 'default' && (
        <span className={s.badgeDot} style={{ background: 'currentColor' }} aria-hidden />
      )}
      {children}
    </span>
  );
}

/**
 * Заголовок секции.
 *
 * `level` по умолчанию 2: на странице такие блоки обычно идут списком.
 * Главному заголовку страницы нужно передать level={1} — ровно один на
 * страницу, иначе ни поиск, ни скринридер не поймут, о чём она.
 */
export function SectionHeading({
  eyebrow,
  title,
  lead,
  id,
  level = 2,
}: {
  eyebrow?: string;
  title: string;
  lead?: string;
  id?: string;
  level?: 1 | 2 | 3;
}) {
  const Heading = `h${level}` as 'h1' | 'h2' | 'h3';

  return (
    <header>
      {eyebrow && <span className={s.eyebrow}>{eyebrow}</span>}
      <Heading id={id} className={s.sectionTitle}>
        {title}
      </Heading>
      {lead && <p className={s.sectionLead}>{lead}</p>}
    </header>
  );
}
