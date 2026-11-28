import Link from 'next/link';
import { Container } from '@/components/ui';
import { Wordmark } from './Bands';
import { CLUB } from '@/lib/club';
import s from './SiteFooter.module.css';

export function SiteFooter() {
  return (
    <footer className={`${s.footer} inverted`}>
      <Container>
        <div className={s.cols}>
          <div>
            <p className={s.brand}>Kazakhstan Top Team</p>
            <p className={s.tagline}>
              Клуб бразильского джиу-джитсу и грэпплинга в Алматы. Детские и взрослые группы.
            </p>
          </div>

          <div>
            <p className={s.colTitle}>Клуб</p>
            <ul className={s.list}>
              <li><Link href="/programs">Программы</Link></li>
              <li><Link href="/schedule">Расписание</Link></li>
              <li><Link href="/coaches">Тренеры</Link></li>
              <li><Link href="/prices">Цены</Link></li>
            </ul>
          </div>

          <div>
            <p className={s.colTitle}>Контакты</p>
            <ul className={s.list}>
              <li>{CLUB.address}</li>
              <li>
                <a href={`tel:${CLUB.phone.replace(/[^\d+]/g, '')}`}>{CLUB.phone}</a>
              </li>
              <li>
                <a href={CLUB.whatsapp} target="_blank" rel="noreferrer">
                  WhatsApp
                </a>
              </li>
            </ul>
          </div>
        </div>

        <Wordmark text="kazakhstantopteam" />

        <div className={s.bottom}>
          <span>© {new Date().getFullYear()} Kazakhstan Top Team</span>
          <Link href="/privacy">Политика конфиденциальности</Link>
        </div>
      </Container>
    </footer>
  );
}
