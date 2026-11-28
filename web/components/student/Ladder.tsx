import { BeltBar } from '@/components/ui/Belt';
import type { Belt } from '@/lib/types';
import { cx } from './kit';
import l from './Ladder.module.css';

/**
 * Лестница: страйпы текущего пояса и следующий пояс.
 * doneLabel — подпись пройденных ступеней («пройдено», «до регистрации»).
 */
export function Ladder({
  belt,
  stripes,
  next,
  doneLabel = 'пройдено',
}: {
  belt: Belt;
  stripes: number;
  next: Belt | null;
  doneLabel?: string;
}) {
  const steps: { b: Belt; s: number; state: 'done' | 'now' | 'future'; sub: string }[] = [];
  for (let s = 0; s <= belt.max_stripes; s++) {
    const state = s < stripes ? 'done' : s === stripes ? 'now' : 'future';
    steps.push({ b: belt, s, state, sub: state === 'now' ? 'вы здесь' : state === 'done' ? doneLabel : 'впереди' });
  }
  if (next) {
    steps.push({ b: next, s: 0, state: 'future', sub: next.max_stripes > 0 ? 'следующий пояс' : 'следующий уровень' });
  }
  return (
    <div className={l.ladder}>
      {steps.map((st) => (
        <div key={`${st.b.code}-${st.s}`} className={cx(l.step, l[st.state])}>
          <span className={l.pt}>{st.state === 'done' ? '✓' : ''}</span>
          <BeltBar code={st.b.code} colorHex={st.b.color_hex} name={st.b.name} stripes={st.s} maxStripes={st.b.max_stripes} size="xs" />
          <span className={l.lbl}>
            <b>
              {st.b.name}
              {st.s ? `, ${st.s} стр.` : ''}
            </b>
            <span>{st.sub}</span>
          </span>
        </div>
      ))}
    </div>
  );
}
