'use client';

import { useState } from 'react';
import { BeltBar } from '@/components/ui/Belt';
import { Ladder } from '@/components/student/Ladder';
import { Block, CountUp, cx, Empty, Head, k, Ring, Skeleton, View } from '@/components/student/kit';
import { beltLabel, criterionValue, plural } from '@/lib/format';
import type { AttendanceMonth, Progress } from '@/lib/types';
import { useApi } from '@/lib/useApi';
import p from './path.module.css';

const MONTHS = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'];
const MONTHS_IN = ['январе', 'феврале', 'марте', 'апреле', 'мае', 'июне', 'июле', 'августе', 'сентябре', 'октябре', 'ноябре', 'декабре'];

function ym(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/** «Путь»: пояс, готовность, цифры, критерии, календарь месяца, лестница. */
export default function PathPage() {
  const progress = useApi<Progress[]>('/me/progress');
  const [disc, setDisc] = useState(0);
  const list = progress.data ?? [];
  const cur = list[disc];

  return (
    <View>
      <Head
        title="Мой путь"
        sub={cur ? `${cur.discipline.name} · ${cur.current_belt.max_stripes > 0 ? 'в поясе' : 'на уровне'} ${inBelt(cur.months_in_belt, cur.days_in_belt)}` : undefined}
      />

      {list.length > 1 && (
        <div className={k.chips}>
          {list.map((x, i) => (
            <button key={x.discipline.id} type="button" className={k.chip} aria-pressed={i === disc} onClick={() => setDisc(i)}>
              {x.discipline.name}
            </button>
          ))}
        </div>
      )}

      {progress.loading ? (
        <>
          <Skeleton h={38} />
          <Skeleton h={132} w={132} />
          <Skeleton h={160} />
        </>
      ) : !cur ? (
        <Empty title="Путь появится с первой группой">
          Тренер добавит вас в группу — и здесь будут пояс, критерии аттестации и календарь тренировок.
        </Empty>
      ) : (
        <ProgressBody p={cur} />
      )}

      <Calendar />
    </View>
  );
}

function inBelt(months: number, days: number) {
  if (months >= 12) {
    const y = Math.floor(months / 12);
    const m = months % 12;
    return `${y} ${plural(y, 'год', 'года', 'лет')}${m ? ` ${m} мес.` : ''}`;
  }
  if (months > 0) return `${months} мес.`;
  return `${days} ${plural(days, 'день', 'дня', 'дней')}`;
}

function ProgressBody({ p: pr }: { p: Progress }) {
  const pct = pr.readiness_pct ?? 0;
  const att = pr.attendance_pct_in_belt ?? pr.attendance_pct_total;

  return (
    <>
      <Block>
        <BeltBar code={pr.current_belt.code} colorHex={pr.current_belt.color_hex} name={pr.current_belt.name} stripes={pr.stripes} maxStripes={pr.current_belt.max_stripes} size="lg" />
        <h2 className={k.h2}>{beltLabel(pr.current_belt.name, pr.stripes, pr.current_belt.max_stripes)}</h2>
        {pr.self_reported && (
          <p className={k.tiny}>Пояс указан вами при регистрации — тренер подтвердит или поправит.</p>
        )}
        {pr.is_default_belt && (
          <p className={k.tiny}>Аттестаций в системе ещё нет — {pr.current_belt.max_stripes > 0 ? 'пояс взят' : 'уровень взят'} по умолчанию. Тренер поправит, если он другой.</p>
        )}
      </Block>

      {pr.next_belt && (
        <div className={p.ringrow}>
          <Ring pct={pct} size={132} label="готовность" />
          <div style={{ display: 'grid', gap: 4 }}>
            <p className={`${k.small} ${k.muted}`}>До {pr.next_belt.max_stripes > 0 ? 'пояса' : 'уровня'} «{pr.next_belt.name}»</p>
            <p style={{ fontWeight: 600 }}>
              {pr.ready_for_promotion ? 'Готовы к аттестации — тренер назначит дату' : `Выполнено ${pr.criteria.filter((c) => c.met).length} из ${pr.criteria.length} критериев`}
            </p>
          </div>
        </div>
      )}

      <div className={k.figures} aria-label="Мой счёт">
        <div>
          <span className={k.num}>
            <CountUp value={pr.training_hours_total} decimals={1} />
          </span>
          <span className={k.tiny}>
            часов
            <br />
            на татами
          </span>
        </div>
        <div>
          <span className={k.num}>
            {att === null ? '—' : <><CountUp value={att} /><small>%</small></>}
          </span>
          <span className={k.tiny}>
            посещаемость
            <br />в поясе
          </span>
        </div>
        <div>
          <span className={k.num}>
            {pr.topics_mastered}
            <small>/{pr.topics_total}</small>
          </span>
          <span className={k.tiny}>
            техник
            <br />
            освоено
          </span>
        </div>
      </div>

      {pr.criteria.length > 0 && (
        <Block title="Критерии аттестации">
          <div className={k.list}>
            {pr.criteria.map((c) => {
              const part = !c.met && c.current_value !== null && c.current_value > 0;
              return (
                <div key={c.code} className={cx(k.row, p.crit)}>
                  <span className={cx(p.box, c.met && p.boxOk, part && p.boxPart)} aria-label={c.met ? 'выполнено' : 'не выполнено'}>
                    {c.met ? '✓' : ''}
                  </span>
                  <span>{c.title}</span>
                  <span className={k.mono}>{criterionValue(c.unit, c.current_value, c.required_value)}</span>
                </div>
              );
            })}
          </div>
        </Block>
      )}

      <Block title={ladderTitle(pr)}>
        <Ladder belt={pr.current_belt} stripes={pr.stripes} next={pr.next_belt} doneLabel={pr.self_reported ? 'до регистрации' : 'пройдено'} />
      </Block>
    </>
  );
}

function ladderTitle(pr: Progress) {
  return pr.current_belt.max_stripes > 0 ? 'Лестница поясов' : 'Лестница уровней';
}

/** Календарь месяца: залитые дни — тренировки, обводка — наблюдателем, чёрная — сегодня. */
function Calendar() {
  const today = new Date();
  const [shift, setShift] = useState(0);
  const first = new Date(today.getFullYear(), today.getMonth() + shift, 1);
  const month = useApi<AttendanceMonth>(`/me/attendance?month=${ym(first)}`);
  const days = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const lead = (first.getDay() + 6) % 7;

  const byDay = new Map<number, 'trained' | 'obs'>();
  for (const it of month.data?.items ?? []) {
    if (it.status !== 'present') continue;
    const d = Number(it.date.slice(8, 10));
    byDay.set(d, it.participation === 'observer' && byDay.get(d) !== 'trained' ? 'obs' : 'trained');
  }
  const isThisMonth = shift === 0;
  const trained = [...byDay.values()].filter((v) => v === 'trained').length;
  const observed = byDay.size - trained;
  const prev = new Date(first.getFullYear(), first.getMonth() - 1, 1);
  const nextM = new Date(first.getFullYear(), first.getMonth() + 1, 1);

  return (
    <Block
      title={MONTHS[first.getMonth()]}
      action={
        <span style={{ display: 'flex', gap: 4 }}>
          <button type="button" className={p.mnav} onClick={() => setShift(shift - 1)}>
            ‹ {MONTHS[prev.getMonth()].toLowerCase()}
          </button>
          {shift < 0 && (
            <button type="button" className={p.mnav} onClick={() => setShift(shift + 1)}>
              {MONTHS[nextM.getMonth()].toLowerCase()} ›
            </button>
          )}
        </span>
      }
    >
      <div className={p.cal} aria-label={`Календарь тренировок, ${MONTHS[first.getMonth()].toLowerCase()}`}>
        {['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'].map((d) => (
          <span key={d} className={p.wd}>
            {d}
          </span>
        ))}
        {Array.from({ length: lead }, (_, i) => (
          <span key={`e${i}`} />
        ))}
        {Array.from({ length: days }, (_, i) => {
          const d = i + 1;
          const st = byDay.get(d);
          return (
            <span key={d} className={cx(p.d, st === 'trained' && p.trained, st === 'obs' && p.obs, isThisMonth && d === today.getDate() && p.today)}>
              {d}
            </span>
          );
        })}
      </div>
      <div className={p.legend}>
        <span><i style={{ background: 'var(--accent)' }} />тренировался</span>
        <span><i style={{ boxShadow: 'inset 0 0 0 2px var(--accent)' }} />наблюдателем</span>
        <span><i style={{ boxShadow: 'inset 0 0 0 2px var(--text)' }} />сегодня</span>
      </div>
      <p className={k.small}>
        {month.loading ? (
          <Skeleton h={16} w={220} />
        ) : month.data && month.data.total > 0 ? (
          <>
            <b>
              {trained} {plural(trained, 'тренировка', 'тренировки', 'тренировок')}
            </b>{' '}
            <span className={k.muted}>
              {observed > 0 && `и ${observed} наблюдателем · `}по расписанию {month.data.total} · {month.data.training_hours} ч на татами
            </span>
          </>
        ) : (
          <span className={k.muted}>
            В {MONTHS_IN[first.getMonth()]} отметок нет. Они появятся после чек-ина на тренировке.
          </span>
        )}
      </p>
    </Block>
  );
}
