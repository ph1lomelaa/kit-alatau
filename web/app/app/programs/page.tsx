'use client';

import { useState } from 'react';
import { Empty, Head, k, View } from '@/components/student/kit';

/**
 * Программы от тренера и библиотека техник. Каталог уже в базе
 * (seeds/curriculum.json: 5 разделов, 40 техник), но API к нему нет —
 * подключается на этапе 17 вместе с видео YouTube и отметкой «я знаю».
 */
export default function ProgramsPage() {
  const [tab, setTab] = useState<'mine' | 'lib'>('mine');
  return (
    <View>
      <Head title="Программы" sub={tab === 'mine' ? 'Для вашей группы и пояса' : 'Каталог клуба: техники по позициям'} />
      <div className={k.chips}>
        <button type="button" className={k.chip} aria-pressed={tab === 'mine'} onClick={() => setTab('mine')}>
          От тренера
        </button>
        <button type="button" className={k.chip} aria-pressed={tab === 'lib'} onClick={() => setTab('lib')}>
          Библиотека техник
        </button>
      </div>
      {tab === 'mine' ? (
        <Empty title="Тренер ещё не добавил программы">
          Здесь появятся программы к аттестации и темы месяца: техники с видео, шаги и отметка «я знаю эту технику».
        </Empty>
      ) : (
        <Empty title="Библиотека скоро откроется">
          Все техники клуба по позициям — боковой контроль, гард, маунт, спина, стойка — с роликами и поиском.
        </Empty>
      )}
    </View>
  );
}
