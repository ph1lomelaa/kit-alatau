import type { Metadata } from 'next';
import { LeadForm } from '@/components/public/LeadForm';
import { Card, Container, Section, SectionHeading } from '@/components/ui';
import { fetchPublic } from '@/lib/api';
import { plural, tenge } from '@/lib/format';
import type { Plan } from '@/lib/types';
import s from './prices.module.css';

export const revalidate = 3600;

export const metadata: Metadata = {
  title: 'Цены и абонементы',
  description: 'Стоимость занятий джиу-джитсу и грэпплингом в Алматы. Первая тренировка бесплатно.',
};

export default async function PricesPage() {
  const plans = await fetchPublic<Plan[]>('/public/plans', []);

  return (
    <Section>
      <Container>
        <SectionHeading
          level={1}
          eyebrow="Абонементы"
          title="Цены"
          lead="Оплата — наличными или переводом на месте. Первая тренировка бесплатна и ни к чему не обязывает."
        />

        <div className={s.grid}>
          {plans.map((plan) => (
            <Card key={plan.id} className={plan.price_kzt === 0 ? s.planFree : undefined}>
              <h3 className={s.planName}>{plan.name}</h3>
              <p className={s.planPrice}>{tenge(plan.price_kzt)}</p>
              <p className={s.planMeta}>
                {plan.sessions_per_week
                  ? `${plan.sessions_per_week} ${plural(plan.sessions_per_week, 'занятие', 'занятия', 'занятий')} в неделю`
                  : 'Без ограничения по количеству'}
                {' · '}
                {plan.duration_days} {plural(plan.duration_days, 'день', 'дня', 'дней')}
              </p>
              {plan.description && <p className={s.planText}>{plan.description}</p>}
            </Card>
          ))}
        </div>

        <div className={s.ask}>
          <div>
            <h3 className={s.askTitle}>Не уверены, что подойдёт?</h3>
            <p className={s.askText}>
              Оставьте заявку — тренер подберёт группу и абонемент под возраст, уровень и
              то, сколько раз в неделю реально получится приходить.
            </p>
          </div>
          <Card>
            <LeadForm source="prices" />
          </Card>
        </div>
      </Container>
    </Section>
  );
}
