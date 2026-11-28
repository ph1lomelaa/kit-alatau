'use client';

import { useState } from 'react';
import { Empty, Head, k, View } from '@/components/student/kit';

/** Клуб со стороны тренера: то, что ученики видят во вкладке «Клуб». Этап 13. */
const TABS = [
  ['news', 'Объявления', 'Объявления для всех, группы или пояса, с закреплением и опросами.'],
  ['comps', 'Турниры', 'Турнир с датой, категориями и дедлайном; видно, кто едет и кто ещё не ответил.'],
  ['events', 'Семинары', 'Семинары и кэмпы: цена, лимит мест, список идущих.'],
  ['shop', 'Заказы', 'Заказы формы клуба и сводка «что привезти»: товар × размер × количество.'],
] as const;

export default function AdminClub() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('news');
  const cur = TABS.find((t) => t[0] === tab)!;
  return (
    <View>
      <Head title="Клуб" sub="Что видят ученики во вкладке «Клуб»" />
      <div className={k.chips}>
        {TABS.map(([id, label]) => (
          <button key={id} type="button" className={k.chip} aria-pressed={id === tab} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      <Empty title="Скоро">{cur[2]}</Empty>
    </View>
  );
}
