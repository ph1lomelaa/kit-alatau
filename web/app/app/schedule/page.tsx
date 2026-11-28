'use client';

import { useState } from 'react';
import { Back, Block, Empty, Head, k, Row, Skeleton, Tag, View } from '@/components/student/kit';
import { timeRange, WEEKDAYS_FULL } from '@/lib/format';
import type { MySchedule, ScheduleSlot } from '@/lib/types';
import { useApi } from '@/lib/useApi';

function weekLabel(now = new Date()) {
  const wd = (now.getDay() + 6) % 7;
  const mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - wd);
  const sun = new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + 6);
  const m = (d: Date) => d.toLocaleDateString('ru-RU', { month: 'long', day: 'numeric' });
  return mon.getMonth() === sun.getMonth()
    ? `Неделя ${mon.getDate()}–${m(sun)}`
    : `Неделя ${m(mon)} – ${m(sun)}`;
}

export default function SchedulePage() {
  const mine = useApi<MySchedule>('/me/schedule');
  const all = useApi<ScheduleSlot[]>('/public/schedule');
  const hasGroups = mine.data?.has_groups ?? false;
  const [scope, setScope] = useState<'mine' | 'all' | null>(null);
  const view = scope ?? (hasGroups ? 'mine' : 'all');

  const myGroupIds = new Set(hasGroups ? mine.data!.slots.map((s) => s.group_id) : []);
  const slots = view === 'mine' ? (mine.data?.slots ?? []) : (all.data ?? []);
  const todayWd = (new Date().getDay() + 6) % 7;
  const loading = view === 'mine' ? mine.loading : all.loading;

  return (
    <View>
      <Back href="/app" label="Главная" />
      <Head title="Расписание" sub={weekLabel()} />

      <div className={k.chips}>
        <button type="button" className={k.chip} aria-pressed={view === 'mine'} onClick={() => setScope('mine')}>
          Мои группы
        </button>
        <button type="button" className={k.chip} aria-pressed={view === 'all'} onClick={() => setScope('all')}>
          Весь клуб
        </button>
      </div>

      {loading ? (
        <>
          <Skeleton h={56} />
          <Skeleton h={56} />
          <Skeleton h={56} />
        </>
      ) : view === 'mine' && !hasGroups ? (
        <Empty title="Вы пока не в группе">
          Тренер добавит вас после первой тренировки. Пока можно выбрать время во вкладке «Весь клуб».
        </Empty>
      ) : (
        WEEKDAYS_FULL.map((day, wd) => {
          const items = slots
            .filter((s) => s.weekday === wd)
            .sort((a, b) => a.start_time.localeCompare(b.start_time));
          if (!items.length) return null;
          return (
            <Block key={day}>
              <span className={k.cap}>
                {day}
                {wd === todayWd ? ' · сегодня' : ''}
              </span>
              <div className={k.list}>
                {items.map((s) => (
                  <Row
                    key={s.id}
                    title={s.group_name}
                    sub={`${timeRange(s.start_time, s.duration_min)} · ${s.discipline}`}
                    end={view === 'all' && myGroupIds.has(s.group_id) ? <Tag tone="acc">моя</Tag> : <span />}
                  />
                ))}
              </div>
            </Block>
          );
        })
      )}
    </View>
  );
}
