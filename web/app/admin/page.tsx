'use client';

import Link from 'next/link';
import { BeltBar } from '@/components/ui/Belt';
import { Block, Empty, Head, k, Row, Skeleton, Tag, View } from '@/components/student/kit';
import { useAuth } from '@/lib/auth';
import { clubTime, WEEKDAYS_FULL } from '@/lib/format';
import type { SessionListItem, StudentList } from '@/lib/types';
import { useApi } from '@/lib/useApi';

/** «Сегодня» тренера: занятия дня с отметкой, ученики, пояса на проверку. */
export default function AdminToday() {
  const { me } = useAuth();
  const sessions = useApi<SessionListItem[]>('/admin/sessions');
  const list = useApi<StudentList>('/admin/students?limit=200');
  const now = new Date();
  const wd = (now.getDay() + 6) % 7;
  const items = list.data?.items ?? [];
  const toCheck = items.filter((s) => s.belts.some((b) => b.self_reported));
  const noGroup = items.filter((s) => s.groups.length === 0).length;

  return (
    <View>
      <Head
        title="Сегодня"
        sub={`${WEEKDAYS_FULL[wd]}, ${now.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })} · ${me?.user.full_name.split(' ')[0] ?? ''}`}
      />

      <Block title="Занятия">
        {sessions.loading ? (
          <Skeleton h={56} />
        ) : sessions.data?.length ? (
          <div className={k.list}>
            {sessions.data.map((s) => (
              <Row
                key={s.id}
                href={`/admin/sessions/${s.id}`}
                title={s.group_name}
                sub={`${clubTime(s.starts_at)}–${clubTime(s.ends_at)} · пришли ${s.present} из ${s.expected}`}
                end={
                  s.status === 'cancelled' ? (
                    <Tag tone="bad">отменено</Tag>
                  ) : s.pending_requests ? (
                    <Tag tone="warn">ждут: {s.pending_requests}</Tag>
                  ) : s.is_now ? (
                    <Tag tone="acc">идёт</Tag>
                  ) : new Date(s.ends_at) < now ? (
                    <Tag>прошло</Tag>
                  ) : (
                    <span className={k.chev} aria-hidden>›</span>
                  )
                }
              />
            ))}
          </div>
        ) : (
          <Empty title="Сегодня занятий нет">По расписанию клуба на этот день ничего не стоит.</Empty>
        )}
      </Block>

      {list.loading ? (
        <Skeleton h={80} />
      ) : (
        <div className={k.figures} aria-label="Ученики">
          <div>
            <span className={k.num}>{list.data?.total ?? 0}</span>
            <span className={k.tiny}>учеников<br />в системе</span>
          </div>
          <div>
            <span className={k.num}>{noGroup}</span>
            <span className={k.tiny}>без<br />группы</span>
          </div>
          <div>
            <span className={k.num} style={toCheck.length ? { color: 'var(--warn)' } : undefined}>{toCheck.length}</span>
            <span className={k.tiny}>поясов<br />проверить</span>
          </div>
        </div>
      )}

      {toCheck.length > 0 && (
        <Block title="Проверить пояс" action={<Link href="/admin/students?f=check" className={k.link}>Все ›</Link>}>
          <p className={`${k.small} ${k.muted}`}>Ученики указали пояс сами при регистрации. Подтвердите или поправьте.</p>
          <div className={k.list}>
            {toCheck.slice(0, 5).map((s) => {
              const b = s.belts.find((x) => x.self_reported)!;
              return (
                <Row
                  key={s.id}
                  href={`/admin/students/${s.id}`}
                  title={s.full_name}
                  sub={`${b.discipline_name} · ${b.belt_name}${b.stripes ? `, ${b.stripes} стр.` : ''}`}
                  end={
                    <span style={{ width: 56, display: 'block' }}>
                      <BeltBar code={b.belt_code} colorHex={b.color_hex} name={b.belt_name} stripes={b.stripes} maxStripes={b.max_stripes} size="xs" />
                    </span>
                  }
                />
              );
            })}
          </div>
        </Block>
      )}
    </View>
  );
}
