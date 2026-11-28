'use client';

import { BeltBar } from '@/components/ui/Belt';
import { plural } from '@/lib/format';
import type { Belt } from '@/lib/types';
import { cx, k } from './kit';
import b from './BeltPicker.module.css';

export interface BeltChoice {
  belt_code: string;
  stripes: number;
  /** «2024-05» из <input type="month"> или пусто. */
  since: string;
}

/** Пояса, подходящие по возрасту: до 15 лет — детская линейка, если она есть. */
export function lineFor(belts: Belt[], age: number | null): Belt[] {
  const kids = age !== null && age <= 15 && belts.some((x) => x.is_kids);
  const line = belts.filter((x) => x.is_kids === kids);
  return (line.length ? line : belts).sort((x, y) => x.order_index - y.order_index);
}

export function ageFrom(birth: string | null | undefined): number | null {
  if (!birth) return null;
  const d = new Date(birth);
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date();
  let age = now.getFullYear() - d.getFullYear();
  if (now.getMonth() < d.getMonth() || (now.getMonth() === d.getMonth() && now.getDate() < d.getDate())) age--;
  return age;
}

/** «2024-05» → «2024-05-01» для API. */
export function monthToDate(m: string): string | undefined {
  return /^\d{4}-\d{2}$/.test(m) ? `${m}-01` : undefined;
}

/**
 * Выбор пояса как в прототипе: тап по поясу, затем по числу страйпов,
 * затем — с какого месяца в этом поясе. У уровней грэпплинга страйпов нет.
 */
export function BeltPicker({
  belts,
  value,
  onChange,
  sinceLabel,
}: {
  belts: Belt[];
  value: BeltChoice;
  onChange: (v: BeltChoice) => void;
  sinceLabel?: string;
}) {
  const cur = belts.find((x) => x.code === value.belt_code) ?? belts[0];
  const isLevel = cur?.max_stripes === 0;
  const thisMonth = new Date().toISOString().slice(0, 7);

  return (
    <div className={b.wrap}>
      <div className={k.field}>
        <span className={b.label}>{isLevel ? 'Уровень' : 'Пояс'}</span>
        <div className={b.belts} role="radiogroup" aria-label={isLevel ? 'Уровень' : 'Пояс'}>
          {belts.map((x) => (
            <button
              key={x.id}
              type="button"
              role="radio"
              aria-checked={x.code === cur?.code}
              className={b.belt}
              onClick={() => onChange({ ...value, belt_code: x.code, stripes: Math.min(value.stripes, x.max_stripes) })}
            >
              <BeltBar code={x.code} colorHex={x.color_hex} name={x.name} maxStripes={0} size="xs" />
              {x.name}
            </button>
          ))}
        </div>
      </div>

      {cur && cur.max_stripes > 0 && (
        <div className={k.field}>
          <span className={b.label}>Страйпы</span>
          <div className={b.stripes} role="radiogroup" aria-label="Страйпы">
            {Array.from({ length: cur.max_stripes + 1 }, (_, n) => (
              <button
                key={n}
                type="button"
                role="radio"
                aria-checked={value.stripes === n}
                aria-label={`${n} ${plural(n, 'страйп', 'страйпа', 'страйпов')}`}
                onClick={() => onChange({ ...value, stripes: n })}
              >
                {n}
              </button>
            ))}
          </div>
        </div>
      )}

      {cur && (
        <div className={b.preview}>
          <BeltBar code={cur.code} colorHex={cur.color_hex} name={cur.name} stripes={value.stripes} maxStripes={cur.max_stripes} size="lg" />
        </div>
      )}

      <div className={k.field}>
        <label htmlFor="belt-since">{sinceLabel ?? (isLevel ? 'На этом уровне с' : 'В этом поясе с')}</label>
        <input
          id="belt-since"
          type="month"
          max={thisMonth}
          value={value.since}
          onChange={(e) => onChange({ ...value, since: e.target.value })}
          className={cx(k.input)}
        />
        <span className={k.hint}>Примерно — от этого считается время {isLevel ? 'на уровне' : 'в поясе'}. Можно оставить пустым.</span>
      </div>
    </div>
  );
}
