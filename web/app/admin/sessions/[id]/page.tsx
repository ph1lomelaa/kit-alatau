'use client';

import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Back, Block, cx, Empty, Head, k, Row, Sheet, Skeleton, Tag, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { clubDate, clubDay, clubTime, initials } from '@/lib/format';
import type { Participation, RosterItem, SessionDetail, StudentList } from '@/lib/types';
import { useApi } from '@/lib/useApi';

const STATUS: Record<SessionDetail['session']['status'], string> = {
  planned: 'по расписанию',
  open: 'идёт отметка',
  closed: 'завершено',
  cancelled: 'отменено',
};

/** Занятие у тренера: запросы «камера не работает», список группы, ручная и массовая отметка. */
export default function SessionPage() {
  const { id } = useParams<{ id: string }>();
  const detail = useApi<SessionDetail>(`/admin/sessions/${id}`);
  const toast = useToast();
  const [menu, setMenu] = useState<RosterItem | null>(null);
  const [other, setOther] = useState(false);
  const [move, setMove] = useState(false);
  const [busy, setBusy] = useState(false);
  const d = detail.data;

  // Пока идёт отметка, список обновляется сам: ученики сканируют QR.
  useEffect(() => {
    if (!d?.is_now) return;
    const t = setInterval(() => void detail.reload(), 5000);
    return () => clearInterval(t);
  }, [d?.is_now, detail.reload]); // eslint-disable-line react-hooks/exhaustive-deps

  async function call(path: string, init: { method: string; body?: unknown }, ok?: string) {
    setBusy(true);
    try {
      await api(`/admin/sessions/${id}${path}`, init);
      await detail.reload();
      if (ok) toast(ok);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Нет связи');
    } finally {
      setBusy(false);
    }
  }
  const markIds = (ids: string[], participation: Participation = 'training', ok?: string) =>
    call('/attendance', { method: 'POST', body: { student_ids: ids, participation } }, ok);

  if (detail.error) {
    return (
      <View>
        <Back href="/admin" label="Сегодня" />
        <Empty title="Занятие не найдено" />
      </View>
    );
  }
  if (!d) {
    return (
      <View>
        <Back href="/admin" label="Сегодня" />
        <Skeleton h={34} w={220} />
        <Skeleton h={200} />
      </View>
    );
  }

  const s = d.session;
  const cancelled = s.status === 'cancelled';
  const present = d.roster.filter((r) => r.attendance).length;
  const waiting = d.roster.filter((r) => !r.attendance && r.in_group);

  return (
    <View>
      <Back href="/admin" label="Сегодня" />
      <Head
        title={s.group_name}
        sub={`${clubDay(s.starts_at)} · ${clubTime(s.starts_at)}–${clubTime(s.ends_at)}`}
      />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <Tag tone={cancelled ? 'bad' : d.is_now ? 'acc' : 'default'}>{STATUS[s.status]}</Tag>
        <span className={k.small}>
          <b>{present}</b> <span className={k.muted}>из {d.roster.filter((r) => r.in_group).length} пришли</span>
        </span>
      </div>
      {s.note && <p className={cx(k.small, k.muted)}>{s.note}</p>}

      {!cancelled && d.is_now && (
        <Link href={`/admin/qr?s=${s.id}`} className={k.btn}>
          Показать QR
        </Link>
      )}

      {d.requests.length > 0 && (
        <Block title="Камера не работает">
          <div className={k.list}>
            {d.requests.map((r) => (
              <Row
                key={r.student_id}
                lead={<span className={k.avSoft}>{initials(r.full_name)}</span>}
                title={r.full_name}
                sub={`просит отметить в ${clubTime(r.created_at)}${r.participation === 'observer' ? ' · наблюдает' : ''}`}
                end={
                  <span style={{ display: 'flex', gap: 6 }}>
                    <button type="button" className={k.headBtn} disabled={busy} onClick={() => markIds([r.student_id], r.participation, 'Отмечен')}>
                      Отметить
                    </button>
                    <button type="button" className={cx(k.chip)} disabled={busy} onClick={() => call(`/requests/${r.student_id}/reject`, { method: 'POST' })}>
                      Нет
                    </button>
                  </span>
                }
              />
            ))}
          </div>
        </Block>
      )}

      <Block
        title="Группа"
        action={
          !cancelled && waiting.length > 1 ? (
            <button type="button" className={k.link} disabled={busy} onClick={() => markIds(waiting.map((w) => w.student_id), 'training', `Отмечено: ${waiting.length}`)}>
              Отметить всех
            </button>
          ) : undefined
        }
      >
        {d.roster.length === 0 ? (
          <Empty title="В группе пока никого">Добавьте учеников в группу в их карточках.</Empty>
        ) : (
          <div className={k.list}>
            {d.roster.map((r) => (
              <Row
                key={r.student_id}
                lead={<span className={k.avSoft}>{initials(r.full_name)}</span>}
                title={r.full_name}
                sub={
                  r.attendance
                    ? `${clubTime(r.attendance.checked_in_at)} · ${r.attendance.method === 'qr' ? 'по QR' : 'отметил тренер'}${r.in_group ? '' : ' · гость'}`
                    : r.has_debt
                      ? 'абонемент истёк'
                      : 'ещё не отмечен'
                }
                end={
                  r.attendance ? (
                    <button type="button" onClick={() => setMenu(r)} style={{ display: 'flex', gap: 4 }} aria-label={`Отметка ${r.full_name}`}>
                      {r.attendance.participation === 'observer' ? <Tag>наблюдает</Tag> : r.attendance.is_late ? <Tag tone="warn">опоздал</Tag> : <Tag tone="ok">пришёл</Tag>}
                    </button>
                  ) : cancelled ? (
                    <span />
                  ) : (
                    <button type="button" className={cx(k.chip)} disabled={busy} onClick={() => markIds([r.student_id])}>
                      Отметить
                    </button>
                  )
                }
              />
            ))}
          </div>
        )}
      </Block>

      {!cancelled && (
        <button type="button" className={cx(k.btn, k.btnSec)} onClick={() => setOther(true)}>
          Отметить ученика из другой группы
        </button>
      )}

      <Block title="Занятие">
        <div className={k.list}>
          <Row title="Перенести или изменить заметку" onClick={() => setMove(true)} />
          {cancelled ? (
            <Row title="Вернуть занятие" sub="Снова будет в расписании" onClick={() => call('', { method: 'PATCH', body: { status: 'planned' } }, 'Занятие возвращено')} />
          ) : (
            <Row title="Отменить занятие" sub="Ученики увидят отмену, отметка закроется" onClick={() => call('', { method: 'PATCH', body: { status: 'cancelled' } }, 'Занятие отменено')} />
          )}
        </div>
      </Block>

      <Sheet open={menu !== null} onClose={() => setMenu(null)}>
        {menu && (
          <>
            <h2 className={k.h2}>{menu.full_name}</h2>
            <button
              type="button"
              className={cx(k.btn, k.btnSec)}
              onClick={() => {
                void markIds([menu.student_id], menu.attendance?.participation === 'observer' ? 'training' : 'observer');
                setMenu(null);
              }}
            >
              {menu.attendance?.participation === 'observer' ? 'Тренировался' : 'Наблюдал — травма'}
            </button>
            <button
              type="button"
              className={cx(k.btn, k.btnOut)}
              onClick={() => {
                void call(`/attendance/${menu.student_id}`, { method: 'DELETE' }, 'Отметка снята');
                setMenu(null);
              }}
            >
              Снять отметку
            </button>
          </>
        )}
      </Sheet>

      <OtherSheet open={other} onClose={() => setOther(false)} onPick={(sid) => { setOther(false); void markIds([sid], 'training', 'Отмечен'); }} />
      <MoveSheet open={move} detail={d} onClose={() => setMove(false)} onSave={async (body) => { setMove(false); await call('', { method: 'PATCH', body }, 'Сохранено'); }} />
    </View>
  );
}

function OtherSheet({ open, onClose, onPick }: { open: boolean; onClose: () => void; onPick: (id: string) => void }) {
  const [q, setQ] = useState('');
  const list = useApi<StudentList>(open && q.trim().length >= 2 ? `/admin/students?limit=20&q=${encodeURIComponent(q.trim())}` : null);
  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className={k.h2}>Отметить гостя</h2>
      <div className={k.field}>
        <label htmlFor="other-q">Имя или телефон</label>
        <input id="other-q" className={k.input} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Минимум 2 буквы" />
      </div>
      <div className={k.list}>
        {(list.data?.items ?? []).map((s) => (
          <Row key={s.id} title={s.full_name} sub={s.groups.map((g) => g.name).join(', ') || 'без группы'} onClick={() => onPick(s.id)} />
        ))}
      </div>
    </Sheet>
  );
}

function MoveSheet({ open, detail, onClose, onSave }: { open: boolean; detail: SessionDetail; onClose: () => void; onSave: (body: Record<string, unknown>) => Promise<void> }) {
  const s = detail.session;
  const start = new Date(s.starts_at);
  // Поля во времени клуба (UTC+5): «2026-11-17» и «19:00».
  const local = clubDate(s.starts_at).toISOString();
  const [day, setDay] = useState(local.slice(0, 10));
  const [time, setTime] = useState(local.slice(11, 16));
  const [dur, setDur] = useState(Math.round((new Date(s.ends_at).getTime() - start.getTime()) / 60000));
  const [note, setNote] = useState(s.note ?? '');
  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className={k.h2}>Перенос и заметка</h2>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
        <div className={k.field}>
          <label htmlFor="mv-day">День</label>
          <input id="mv-day" type="date" className={k.input} value={day} onChange={(e) => setDay(e.target.value)} />
        </div>
        <div className={k.field}>
          <label htmlFor="mv-time">Начало</label>
          <input id="mv-time" type="time" className={k.input} value={time} onChange={(e) => setTime(e.target.value)} />
        </div>
      </div>
      <div className={k.field}>
        <label htmlFor="mv-dur">Длительность, мин</label>
        <input id="mv-dur" type="number" min={15} max={360} step={15} className={k.input} value={dur} onChange={(e) => setDur(Number(e.target.value))} />
      </div>
      <div className={k.field}>
        <label htmlFor="mv-note">Заметка для учеников</label>
        <input id="mv-note" className={k.input} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Например: зал занят до 11:00" />
      </div>
      <button type="button" className={k.btn} onClick={() => onSave({ starts_at: `${day}T${time}:00+05:00`, duration_min: dur, note })}>
        Сохранить
      </button>
    </Sheet>
  );
}
