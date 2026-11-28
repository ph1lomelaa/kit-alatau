'use client';

import { useState } from 'react';
import { Empty, Head, k, View } from '@/components/student/kit';

/** Клуб: объявления, соревнования, семинары и кэмпы, магазин (ROADMAP раздел 10). Пока без API. */
const TABS = [
  ['news', 'Объявления', 'Объявлений пока нет', 'Тренер будет писать сюда о переносах, аттестациях и новостях клуба.'],
  ['comps', 'Соревнования', 'Турниров пока нет', 'Здесь появятся турниры: дата, город, категории и ответ «участвую / думаю / нет».'],
  ['events', 'Семинары и кэмпы', 'Событий пока нет', 'Семинары приглашённых тренеров и выездные кэмпы с записью и ценой.'],
  ['shop', 'Магазин', 'Магазин скоро откроется', 'Форма клуба: ги, рашгарды, пояса. Выбираете размер — тренер приносит на тренировку.'],
] as const;

export default function ClubPage() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('news');
  const cur = TABS.find((t) => t[0] === tab)!;
  return (
    <View>
      <Head title="Клуб" sub="Новости, турниры, события и форма" />
      <div className={k.chips}>
        {TABS.map(([id, label]) => (
          <button key={id} type="button" className={k.chip} aria-pressed={id === tab} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      <Empty title={cur[2]}>{cur[3]}</Empty>
    </View>
  );
}
