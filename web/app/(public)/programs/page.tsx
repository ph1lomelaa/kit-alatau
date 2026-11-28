import type { Metadata } from 'next';
import { Belt } from '@/components/ui/Belt';
import { ButtonLink, Card, Container, Section, SectionHeading } from '@/components/ui';
import { fetchPublic } from '@/lib/api';
import { AGE_GROUP_LABEL } from '@/lib/format';
import type { Belt as BeltType, Group } from '@/lib/types';
import s from './programs.module.css';

export const revalidate = 3600;

export const metadata: Metadata = {
  title: 'Программы',
  description:
    'Программы клуба Kazakhstan Top Team: бразильское джиу-джитсу в ги и грэпплинг без ги, ' +
    'детские и взрослые группы в Алматы.',
};

export default async function ProgramsPage() {
  const [groups, belts] = await Promise.all([
    fetchPublic<Group[]>('/public/groups', []),
    fetchPublic<BeltType[]>('/public/belts', []),
  ]);

  const adultBelts = belts.filter((b) => !b.is_kids && b.max_stripes > 0);

  return (
    <>
      <Section>
        <Container>
          <SectionHeading
            level={1}
            eyebrow="Чему учим"
            title="Программы"
            lead="Одна школа, две дисциплины. База общая, различия — в захватах и темпе."
          />

          <div className={s.grid}>
            {groups.map((group) => (
              <Card key={group.id}>
                <p className={s.groupMeta}>
                  {group.discipline.name} · {AGE_GROUP_LABEL[group.age_group] ?? group.age_group}
                </p>
                <h3 className={s.groupName}>{group.name}</h3>
                {group.age_min !== null && (
                  <p className={s.groupAge}>
                    {group.age_max === null
                      ? `от ${group.age_min} лет`
                      : `${group.age_min}–${group.age_max} лет`}
                  </p>
                )}
                {group.discipline.description && (
                  <p className={s.groupText}>{group.discipline.description}</p>
                )}
              </Card>
            ))}
          </div>
        </Container>
      </Section>

      <Section bordered>
        <Container>
          <SectionHeading
            eyebrow="Как считается прогресс"
            title="Пояса"
            lead="Пояс не выдаётся «по ощущению». К каждому переходу привязаны часы на татами, посещаемость, освоенные техники, время в поясе и старты на соревнованиях."
          />

          <div className={s.belts}>
            {adultBelts.map((belt) => (
              <Belt
                key={belt.id}
                name={belt.name}
                colorHex={belt.color_hex}
                maxStripes={belt.max_stripes}
              />
            ))}
          </div>

          <p className={s.beltsNote}>
            У детей своя сетка — от белого до зелёного, с переходом во взрослую после 16 лет.
          </p>

          <div style={{ marginTop: 'var(--space-12)' }}>
            <ButtonLink href="/#trial" size="large">
              Попробовать бесплатно
            </ButtonLink>
          </div>
        </Container>
      </Section>
    </>
  );
}
