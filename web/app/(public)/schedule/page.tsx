import type { Metadata } from 'next';
import { ScheduleGrid } from '@/components/public/ScheduleGrid';
import { ButtonLink, Container, Section, SectionHeading } from '@/components/ui';
import { fetchPublic } from '@/lib/api';
import type { ScheduleSlot } from '@/lib/types';

export const revalidate = 3600;

export const metadata: Metadata = {
  title: 'Расписание тренировок',
  description:
    'Расписание тренировок по BJJ и грэпплингу в Алматы: детские группы в 19:00, ' +
    'взрослые в 20:00. Мкр Мамыр-7, 21.',
};

export default async function SchedulePage() {
  const schedule = await fetchPublic<ScheduleSlot[]>('/public/schedule', []);

  return (
    <Section>
      <Container>
        <SectionHeading
          level={1}
          eyebrow="Шесть дней в неделю"
          title="Расписание"
          lead="BJJ и грэпплинг чередуются по дням, детские и взрослые группы идут подряд — родителям удобно приезжать один раз."
        />
        <div style={{ marginTop: 'var(--space-12)' }}>
          <ScheduleGrid slots={schedule} />
        </div>
        <div style={{ marginTop: 'var(--space-12)' }}>
          <ButtonLink href="/#trial" size="large">
            Записаться на пробную
          </ButtonLink>
        </div>
      </Container>
    </Section>
  );
}
