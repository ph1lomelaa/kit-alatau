'use client';

import Link from 'next/link';
import { BeltBar } from '@/components/ui/Belt';
import { Empty, Head, k, Ring, Skeleton, View } from '@/components/student/kit';
import { useAuth } from '@/lib/auth';
import { beltLabel, hhmm, inHuman, initials, nextSlot, plural, WEEKDAYS_FULL } from '@/lib/format';
import type { MySchedule, Progress } from '@/lib/types';
import { useApi } from '@/lib/useApi';
import h from './home.module.css';

/**
 * Главная — только две вещи и много воздуха (решение по прототипу v2.1):
 * ближайшая тренировка и прогресс к следующему поясу.
 */
export default function AppHome() {
  const { me } = useAuth();
  const name = me?.user.full_name ?? '';
  const schedule = useApi<MySchedule>('/me/schedule');
  const progress = useApi<Progress[]>('/me/progress');

  return (
    <View>
      <Head
        title={`Привет, ${name.split(' ')[0]}`}
        right={
          <Link href="/app/profile" className={k.av} aria-label="Профиль">
            {initials(name)}
          </Link>
        }
      />
      <NextTraining data={schedule.data} />
      <BeltProgress data={progress.data} loading={progress.loading} />
    </View>
  );
}

function NextTraining({ data }: { data: MySchedule | undefined }) {
  if (!data) {
    return (
      <div className={h.next}>
        <Skeleton h={14} w={80} />
        <Skeleton h={70} w={200} />
        <Skeleton h={22} w={240} />
      </div>
    );
  }
  const next = nextSlot(data.slots);
  if (!data.has_groups || !next) {
    return (
      <Empty title="Вы пока не в группе" action={<Link href="/app/schedule" className={k.link}>Расписание клуба ›</Link>}>
        Тренер добавит вас в группу после первой тренировки — тогда здесь появится ваше ближайшее занятие.
      </Empty>
    );
  }
  const { slot, inMin } = next;
  const wdNow = (new Date().getDay() + 6) % 7;
  const day =
    slot.weekday === wdNow && inMin < 1440
      ? 'Сегодня'
      : slot.weekday === (wdNow + 1) % 7
        ? 'Завтра'
        : WEEKDAYS_FULL[slot.weekday];

  return (
    <Link href="/app/schedule" className={h.next} aria-label="Ближайшая тренировка, открыть расписание">
      <span className={k.cap}>{day}</span>
      <span className={`${k.num} ${h.time}`}>{hhmm(slot.start_time)}</span>
      <span className={h.group}>{slot.group_name}</span>
      <span className={`${k.small} ${k.muted}`}>
        через {inHuman(inMin)} · {slot.duration_min} мин · <span className={k.link}>расписание ›</span>
      </span>
    </Link>
  );
}

function BeltProgress({ data, loading }: { data: Progress[] | undefined; loading: boolean }) {
  if (loading) {
    return (
      <div className={h.progress}>
        <Skeleton h={196} w={196} />
        <Skeleton h={38} w={280} />
      </div>
    );
  }
  const p = data?.[0];
  if (!p) {
    return (
      <div className={h.progress}>
        <Empty title="Путь к поясу появится с группой">
          Как только вы начнёте ходить в группу, здесь будет видно, сколько осталось до следующего пояса.
        </Empty>
      </div>
    );
  }

  const pct = p.readiness_pct ?? 0;
  const next = p.next_belt;
  const left = leftSummary(p);

  return (
    <Link href="/app/path" className={h.progress} aria-label="Мой путь">
      {next && <Ring pct={pct} size={196} label={p.current_belt.max_stripes > 0 ? 'до следующего пояса' : 'до следующего уровня'} />}
      <span className={h.belt}>
        <BeltBar code={p.current_belt.code} colorHex={p.current_belt.color_hex} name={p.current_belt.name} stripes={p.stripes} maxStripes={p.current_belt.max_stripes} size="lg" />
      </span>
      <span className={h.beltName}>{beltLabel(p.current_belt.name, p.stripes, p.current_belt.max_stripes)}</span>
      <span className={`${k.small} ${k.muted}`}>
        {p.ready_for_promotion ? 'Все критерии выполнены — тренер назначит аттестацию' : left}
      </span>
    </Link>
  );
}

/** «Осталось 14 часов и 3 месяца в поясе» — из невыполненных числовых критериев. */
function leftSummary(p: Progress): string {
  const parts: string[] = [];
  for (const c of p.criteria) {
    if (c.met || c.current_value === null) continue;
    const gap = Math.ceil(c.required_value - c.current_value);
    if (c.unit === 'hours') parts.push(`${gap} ${plural(gap, 'час', 'часа', 'часов')}`);
    if (c.unit === 'months_in_belt') parts.push(`${gap} ${plural(gap, 'месяц', 'месяца', 'месяцев')} ${p.current_belt.max_stripes > 0 ? 'в поясе' : 'на уровне'}`);
  }
  if (!parts.length) return p.next_belt ? 'Откройте «Путь», чтобы увидеть критерии' : 'Высший пояс линейки';
  return `Осталось ${parts.join(' и ')}`;
}
