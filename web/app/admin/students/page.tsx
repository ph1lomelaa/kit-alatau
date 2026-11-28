'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { BeltBar } from '@/components/ui/Belt';
import { Empty, Head, k, Row, Skeleton, Tag, View } from '@/components/student/kit';
import { initials, plural } from '@/lib/format';
import type { Group, StudentList, StudentListItem } from '@/lib/types';
import { useApi } from '@/lib/useApi';

type Filter = 'all' | 'check' | 'nogroup' | 'gone' | `g:${string}`;

const DAY = 86_400_000;

/** «Пропал»: был хотя бы раз, но не приходил 21+ день. Кто не был ни разу — в «без группы» или новые. */
function isGone(s: StudentListItem) {
  return s.last_visit_at !== null && Date.now() - new Date(s.last_visit_at).getTime() >= 21 * DAY;
}

function lastSeen(s: StudentListItem) {
  if (!s.last_visit_at) return 'ещё не отмечался';
  const days = Math.floor((Date.now() - new Date(s.last_visit_at).getTime()) / DAY);
  if (days <= 0) return 'был сегодня';
  if (days === 1) return 'был вчера';
  return `был ${days} ${plural(days, 'день', 'дня', 'дней')} назад`;
}

export default function StudentsPage() {
  const [q, setQ] = useState('');
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<Filter>('all');

  // Ссылка «Все ›» с экрана «Сегодня» открывает сразу нужный фильтр.
  useEffect(() => {
    const f = new URLSearchParams(window.location.search).get('f');
    if (f === 'check' || f === 'nogroup' || f === 'gone') setFilter(f);
  }, []);
  useEffect(() => {
    const t = setTimeout(() => setQuery(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);

  const list = useApi<StudentList>(`/admin/students?limit=200${query ? `&q=${encodeURIComponent(query)}` : ''}`);
  const groups = useApi<Group[]>('/public/groups');
  const all = list.data?.items ?? [];

  const pass = (s: StudentListItem) => {
    if (filter === 'check') return s.belts.some((b) => b.self_reported);
    if (filter === 'nogroup') return s.groups.length === 0;
    if (filter === 'gone') return isGone(s);
    if (filter.startsWith('g:')) return s.groups.some((g) => g.id === filter.slice(2));
    return true;
  };
  const shown = all.filter(pass);
  const count = (f: (s: StudentListItem) => boolean) => all.filter(f).length;

  const chips: [Filter, string, number?][] = [
    ['all', 'Все', all.length],
    ['check', 'Проверить пояс', count((s) => s.belts.some((b) => b.self_reported))],
    ['nogroup', 'Без группы', count((s) => s.groups.length === 0)],
    ['gone', 'Пропали 3+ нед.', count(isGone)],
    ...(groups.data ?? []).map((g): [Filter, string] => [`g:${g.id}`, g.name]),
  ];

  return (
    <View>
      <Head
        title="Ученики"
        sub={list.data ? `${list.data.total} ${plural(list.data.total, 'человек', 'человека', 'человек')}` : undefined}
        right={<Link href="/admin/students/new" className={k.headBtn}>+ Добавить</Link>}
      />

      <div className={k.field}>
        <label htmlFor="search">Поиск</label>
        <input id="search" type="search" className={k.input} placeholder="Имя или часть телефона" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>

      <div className={k.chips}>
        {chips.map(([id, label, n]) => (
          <button key={id} type="button" className={k.chip} aria-pressed={filter === id} onClick={() => setFilter(id)}>
            {label}
            {n !== undefined && n > 0 && <span style={{ opacity: 0.6, marginLeft: 6 }}>{n}</span>}
          </button>
        ))}
      </div>

      {list.loading ? (
        <>
          <Skeleton h={56} />
          <Skeleton h={56} />
          <Skeleton h={56} />
        </>
      ) : list.error ? (
        <Empty title="Не удалось загрузить">Проверьте связь и обновите страницу.</Empty>
      ) : shown.length === 0 ? (
        <Empty title={query ? 'Никого не нашли' : 'Здесь пока никого'}>
          {query ? 'Попробуйте часть имени или последние цифры телефона.' : 'Под этот фильтр сейчас никто не подходит.'}
        </Empty>
      ) : (
        <div className={k.list}>
          {shown.map((s) => {
            const b = s.belts[0];
            const check = s.belts.some((x) => x.self_reported);
            return (
              <Row
                key={s.id}
                href={`/admin/students/${s.id}`}
                lead={<span className={k.avSoft}>{initials(s.full_name)}</span>}
                title={s.full_name}
                sub={`${s.groups.map((g) => g.name).join(', ') || 'без группы'} · ${lastSeen(s)}`}
                end={
                  <span style={{ display: 'grid', gap: 6, justifyItems: 'end' }}>
                    {b ? (
                      <span style={{ display: 'block', width: 56 }}>
                        <BeltBar code={b.belt_code} colorHex={b.color_hex} name={b.belt_name} stripes={b.stripes} maxStripes={b.max_stripes} size="xs" />
                      </span>
                    ) : null}
                    {check ? <Tag tone="warn">проверить</Tag> : isGone(s) ? <Tag tone="bad">пропал</Tag> : null}
                  </span>
                }
              />
            );
          })}
        </div>
      )}
    </View>
  );
}
