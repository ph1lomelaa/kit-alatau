import { ProgramBand, Shout } from '@/components/public/Bands';
import { Hero } from '@/components/public/Hero';
import { LeadForm } from '@/components/public/LeadForm';
import { Marquee } from '@/components/public/Marquee';
import { ScheduleGrid } from '@/components/public/ScheduleGrid';
import { Card, Container, Section, SectionHeading } from '@/components/ui';
import { fetchPublic } from '@/lib/api';
import type { ScheduleSlot } from '@/lib/types';
import s from './page.module.css';

// Витрина пересобирается раз в час: расписание меняется редко,
// а держать страницу динамической ради этого — терять SEO и скорость.
export const revalidate = 3600;

/**
 * Порядок блоков повторяет референс: экран-приветствие → кто мы →
 * разворот с призывом → программы полноэкранными полосами → расписание →
 * контакты крупно. Бегущие строки держат ритм между блоками.
 */

const PROGRAMS = [
  {
    kicker: 'Ги · взрослые',
    title: 'Бразильское джиу-джитсу',
    text:
      'Классика в кимоно: контроль, переходы, болевые и удушающие. Прогресс размечен ' +
      'поясами и полосками, а критерии перехода известны заранее — часы на татами, ' +
      'посещаемость, освоенные техники и старты на турнирах.',
  },
  {
    kicker: 'Ноги · взрослые',
    title: 'Грэпплинг',
    text:
      'Борьба без кимоно: броски, переводы в партер, контроль и сабмишены. Быстрее ' +
      'и динамичнее ги, уровни Beginner — Intermediate — Advanced вместо поясов.',
  },
  {
    kicker: 'Дети 6–12 лет',
    title: 'Детские группы',
    text:
      'База, координация и дисциплина без силовой нагрузки. Своя сетка поясов — ' +
      'от белого до зелёного. Родитель видит посещаемость и прогресс ребёнка в кабинете.',
  },
];

const STEPS = [
  { title: 'Оставьте заявку', text: 'Имя и телефон — этого достаточно.' },
  { title: 'Тренер перезвонит', text: 'Подберём группу по возрасту и уровню, назовём время.' },
  { title: 'Приходите', text: 'Форма не нужна: футболка и шорты без карманов.' },
];

export default async function HomePage() {
  const schedule = await fetchPublic<ScheduleSlot[]>('/public/schedule', []);

  return (
    <>
      <Hero />

      <Marquee
        items={['Джиу-джитсу', 'Грэпплинг', 'Дети', 'Взрослые']}
        size="var(--display-m)"
        duration={28}
      />

      <Section>
        <Container>
          <SectionHeading
            eyebrow="Кто мы"
            title="Клуб, а не абонемент в зал"
            lead="Kazakhstan Top Team — команда в Алматы, где ходят годами: от первой тренировки
              до чёрного пояса. Тренеры — действующие спортсмены, программа общая для ги и ноги,
              а каждая тренировка попадает в учёт и видна в кабинете."
          />
        </Container>
      </Section>

      <Shout
        first="Первая"
        second="бесплатно"
        text="Пробная тренировка ни к чему не обязывает. Приходите смотреть и пробовать — покупать в первый день ничего не нужно."
        href="#trial"
        action="Записаться"
      />

      <Section>
        <Container>
          <SectionHeading eyebrow="Чему учим" title="Программы" />
        </Container>
      </Section>

      <Marquee
        items={['Программы']}
        size="var(--display-l)"
        duration={22}
        outline
        bare
        reverse
      />

      {PROGRAMS.map((program) => (
        <ProgramBand key={program.title} {...program} />
      ))}

      <Section>
        <Container>
          <SectionHeading
            eyebrow="Когда приходить"
            title="Расписание"
            lead="Детские группы в 19:00, взрослые в 20:00. BJJ и грэпплинг чередуются по дням."
          />
          <div className={s.afterHeading}>
            <ScheduleGrid slots={schedule} />
          </div>
          <p className={s.scheduleFoot}>
            В дни соревнований расписание может смещаться — актуальное всегда в кабинете.
          </p>
        </Container>
      </Section>

      <Section bordered id="trial">
        <Container>
          <div className={s.trial}>
            <div>
              <SectionHeading eyebrow="Как начать" title="Записаться" />
              <ol className={s.steps}>
                {STEPS.map((step) => (
                  <li key={step.title} className={s.step}>
                    <div>
                      <p className={s.stepTitle}>{step.title}</p>
                      <p className={s.stepText}>{step.text}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>

            <Card>
              <LeadForm source="home" />
            </Card>
          </div>
        </Container>
      </Section>

      <Marquee
        items={['Kazakhstan Top Team']}
        size="var(--display-l)"
        duration={26}
        outline
      />
    </>
  );
}
