import { ButtonLink, Container } from '@/components/ui';
import s from './Hero.module.css';

export function Hero() {
  return (
    <section className={`${s.hero} inverted`}>
      <div className={s.media} aria-hidden />
      <div className={s.scrim} aria-hidden />

      <Container className={s.content}>
        <span className={s.eyebrow}>Алматы · Мкр Мамыр-7, 21</span>

        <h1 className={s.title}>
          Добро пожаловать
          <br />
          в Kazakhstan Top Team
        </h1>

        <p className={s.lead}>
          Бразильское джиу-джитсу и грэпплинг. Дети и взрослые, ги и ноги,
          программа по поясам и понятные критерии аттестации.
        </p>

        <div className={s.actions}>
          <ButtonLink href="/#trial" size="large">
            Бесплатная пробная
          </ButtonLink>
          <ButtonLink href="/schedule" size="large" variant="secondary">
            Расписание
          </ButtonLink>
        </div>
      </Container>

      <span className={s.scroll} aria-hidden>
        ↓ Листайте
      </span>
    </section>
  );
}
