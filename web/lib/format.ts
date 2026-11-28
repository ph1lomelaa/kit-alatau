/** Форматирование данных клуба. Одно место, чтобы подписи не расходились. */

export const WEEKDAYS_SHORT = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
export const WEEKDAYS_FULL = [
  'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье',
];

/** «19:00:00» → «19:00» */
export function hhmm(time: string): string {
  return time.slice(0, 5);
}

/** Начало и длительность → «19:00–20:00»: на стене расписание висит именно так. */
export function timeRange(startTime: string, durationMin: number): string {
  const [h, m] = startTime.split(':').map(Number);
  const end = h * 60 + m + durationMin;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(h)}:${pad(m)}–${pad(Math.floor(end / 60) % 24)}:${pad(end % 60)}`;
}

export function tenge(amount: number): string {
  return amount === 0 ? 'бесплатно' : `${amount.toLocaleString('ru-RU')} ₸`;
}

export const AGE_GROUP_LABEL: Record<string, string> = {
  kids: 'Дети',
  teens: 'Подростки',
  adults: 'Взрослые',
};

/** Склонение по-русски: 1 занятие, 2 занятия, 5 занятий. */
export function plural(n: number, one: string, few: string, many: string): string {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

/** Значение критерия пояса в строку: «128/100», «87%», «9/12 мес». */
export function criterionValue(unit: string, current: number | null, required: number): string {
  if (current === null) return 'тренер';
  const r = (n: number) => Math.round(n * 10) / 10;
  switch (unit) {
    case 'attendance_pct':
    case 'topics_ratio':
      return `${Math.round(current)}/${Math.round(required)}%`;
    case 'months_in_belt':
      return `${r(current)}/${r(required)} мес`;
    case 'hours':
      return `${r(current)}/${r(required)} ч`;
    default:
      return `${r(current)}/${r(required)}`;
  }
}

/**
 * Пояс + страйпы: «Синий пояс · 2 страйпа».
 * Без страйпов в линейке (грэпплинг: Beginner, Intermediate…) — это уровень, а не пояс.
 */
export function beltLabel(name: string, stripes: number, maxStripes = 4): string {
  if (maxStripes === 0) return `Уровень ${name}`;
  if (!stripes) return `${name} пояс`;
  return `${name} пояс · ${stripes} ${plural(stripes, 'страйп', 'страйпа', 'страйпов')}`;
}

/** Ближайшее занятие из недельной сетки: сегодня позже текущего времени или в следующие дни. */
export function nextSlot<T extends { weekday: number; start_time: string }>(slots: T[], now = new Date()) {
  const wd = (now.getDay() + 6) % 7; // 0 — понедельник
  const mins = now.getHours() * 60 + now.getMinutes();
  let best: { slot: T; inMin: number } | null = null;
  for (const slot of slots) {
    const [h, m] = slot.start_time.split(':').map(Number);
    let delta = (slot.weekday - wd) * 1440 + h * 60 + m - mins;
    if (delta < 0) delta += 7 * 1440;
    if (!best || delta < best.inMin) best = { slot, inMin: delta };
  }
  return best;
}

/** 135 минут → «2 ч 15 мин»; больше суток — «через 2 дня». */
export function inHuman(min: number): string {
  if (min < 60) return `${min} мин`;
  if (min < 1440) {
    const h = Math.floor(min / 60);
    const m = min % 60;
    return m ? `${h} ч ${m} мин` : `${h} ч`;
  }
  const d = Math.round(min / 1440);
  return `${d} ${plural(d, 'день', 'дня', 'дней')}`;
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
}

/**
 * Время клуба — фиксированное UTC+5, как в бэкенде (app/core/clock.py).
 * Не 'Asia/Almaty': Алматы перешла на +5 в марте 2024, и браузер со старой
 * базой часовых поясов показал бы время на час позже.
 */
const CLUB_OFFSET_MS = 5 * 3600_000;

/** Дата в «часах клуба»: читать её через getUTC*() или с timeZone: 'UTC'. */
export function clubDate(iso: string): Date {
  return new Date(new Date(iso).getTime() + CLUB_OFFSET_MS);
}

/** ISO-время → «19:00» по времени клуба, независимо от часового пояса телефона. */
export function clubTime(iso: string): string {
  return clubDate(iso).toISOString().slice(11, 16);
}

/** ISO-время → «пятница, 13 ноября» по дате клуба. */
export function clubDay(iso: string): string {
  return clubDate(iso).toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
}
