import type { Metadata } from 'next';
import { Card, Container, Section, SectionHeading } from '@/components/ui';
import { Belt } from '@/components/ui/Belt';
import s from './coaches.module.css';

export const metadata: Metadata = {
  title: 'Тренеры',
  description: 'Тренерский состав клуба Kazakhstan Top Team в Алматы.',
};

/**
 * Состав пока в коде: тренеров двое, меняются они редко, а до съёмки
 * и сверки регалий переносить это в БД рано. Спринт 4 заведёт их
 * как пользователей с ролью trainer и заберёт данные оттуда.
 */
const COACHES = [
  {
    name: 'Имя Фамилия',
    role: 'Главный тренер, основатель клуба',
    belt: { name: 'Чёрный пояс', color: '#18181B', stripes: 1 },
    bio: 'Ведёт взрослые группы BJJ и грэпплинга. Отвечает за программу и аттестации.',
  },
  {
    name: 'Имя Фамилия',
    role: 'Тренер детских групп',
    belt: { name: 'Коричневый пояс', color: '#78350F', stripes: 3 },
    bio: 'Работает с детьми 6–12 лет: база, дисциплина, подготовка к первым стартам.',
  },
];

export default function CoachesPage() {
  return (
    <Section>
      <Container>
        <SectionHeading
          level={1}
          eyebrow="Кто ведёт"
          title="Тренеры"
          lead="Взрослые и детские группы ведут действующие спортсмены — те же люди, что выступают на турнирах."
        />

        <div className={s.grid}>
          {COACHES.map((coach, i) => (
            <Card key={i}>
              <div className={s.photo} aria-hidden />
              <h3 className={s.name}>{coach.name}</h3>
              <p className={s.role}>{coach.role}</p>
              <div className={s.belt}>
                <Belt
                  name={coach.belt.name}
                  colorHex={coach.belt.color}
                  stripes={coach.belt.stripes}
                />
              </div>
              <p className={s.bio}>{coach.bio}</p>
            </Card>
          ))}
        </div>

        <p className={s.note}>
          Имена, регалии и фотографии тренеров заполняются после съёмки в зале.
        </p>
      </Container>
    </Section>
  );
}
