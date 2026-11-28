import { AGE_GROUP_LABEL, WEEKDAYS_FULL, timeRange } from '@/lib/format';
import type { ScheduleSlot } from '@/lib/types';
import s from './ScheduleGrid.module.css';

export function ScheduleGrid({ slots }: { slots: ScheduleSlot[] }) {
  if (slots.length === 0) {
    return (
      <p className={s.empty}>
        Расписание уточняется. Позвоните — подскажем время ближайшей тренировки.
      </p>
    );
  }

  // Воскресенье показываем как выходной, а не прячем: отсутствие строки
  // читается как «данные не загрузились», а пустой день — как выходной.
  const byDay = WEEKDAYS_FULL.map((name, weekday) => ({
    name,
    weekday,
    slots: slots
      .filter((slot) => slot.weekday === weekday)
      .sort((a, b) => a.start_time.localeCompare(b.start_time)),
  }));

  return (
    <div className={s.days}>
      {byDay.map((day) => (
        <div key={day.weekday} className={`${s.day} ${day.slots.length === 0 ? s.dayEmpty : ''}`}>
          <h3 className={s.dayName}>{day.name}</h3>
          {day.slots.length === 0 ? (
            <p className={s.rest}>Выходной</p>
          ) : (
            <div className={s.slots}>
              {day.slots.map((slot) => (
                <div key={slot.id} className={s.slot}>
                  <span className={s.time}>{timeRange(slot.start_time, slot.duration_min)}</span>
                  <span className={s.group}>{slot.group_name}</span>
                  <span className={s.meta}>
                    {slot.discipline} · {AGE_GROUP_LABEL[slot.age_group] ?? slot.age_group}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
