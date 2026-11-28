import type { Metadata } from 'next';
import { LeadForm } from '@/components/public/LeadForm';
import { Card, Container, Section, SectionHeading } from '@/components/ui';
import { CLUB } from '@/lib/club';
import s from './contacts.module.css';

export const metadata: Metadata = {
  title: 'Контакты',
  description: `Как добраться до клуба Kazakhstan Top Team: ${CLUB.address}. Телефон и WhatsApp.`,
};

/**
 * Разметка LocalBusiness: без неё клуб не попадёт в карточку организации
 * в поиске, а найти зал должны в том числе те, кто ищет «рядом со мной».
 */
const jsonLd = {
  '@context': 'https://schema.org',
  '@type': 'SportsActivityLocation',
  name: CLUB.name,
  address: {
    '@type': 'PostalAddress',
    streetAddress: 'мкр Мамыр-7, 21',
    addressLocality: CLUB.city,
    addressCountry: 'KZ',
  },
  geo: { '@type': 'GeoCoordinates', latitude: CLUB.geo.lat, longitude: CLUB.geo.lng },
  telephone: CLUB.phone,
  sport: ['Brazilian Jiu-Jitsu', 'Grappling'],
};

export default function ContactsPage() {
  return (
    <Section>
      <Container>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />

        <SectionHeading
          level={1}
          eyebrow="Где нас найти"
          title="Контакты"
          lead="Заходите на тренировку или позвоните — ответим и подскажем, когда лучше прийти в первый раз."
        />

        <div className={s.layout}>
          <div className={s.info}>
            <dl className={s.list}>
              <div className={s.row}>
                <dt className={s.term}>Адрес</dt>
                <dd className={s.value}>{CLUB.address}</dd>
              </div>
              <div className={s.row}>
                <dt className={s.term}>Телефон</dt>
                <dd className={s.value}>
                  <a href={`tel:${CLUB.phone.replace(/[^\d+]/g, '')}`}>{CLUB.phone}</a>
                </dd>
              </div>
              <div className={s.row}>
                <dt className={s.term}>WhatsApp</dt>
                <dd className={s.value}>
                  <a href={CLUB.whatsapp} target="_blank" rel="noreferrer">
                    Написать в WhatsApp
                  </a>
                </dd>
              </div>
              <div className={s.row}>
                <dt className={s.term}>Тренировки</dt>
                <dd className={s.value}>Пн–Сб, 19:00–21:30</dd>
              </div>
            </dl>

            <div className={s.map} aria-hidden />
            <p className={s.mapNote}>Карта подключается на этапе публикации сайта.</p>
          </div>

          <Card>
            <h2 className={s.formTitle}>Записаться на пробную</h2>
            <div style={{ marginTop: 'var(--space-6)' }}>
              <LeadForm source="contacts" />
            </div>
          </Card>
        </div>
      </Container>
    </Section>
  );
}
