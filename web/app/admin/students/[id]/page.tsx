'use client';

import { useParams } from 'next/navigation';
import { useState } from 'react';
import { BeltBar } from '@/components/ui/Belt';
import { ageFrom, BeltPicker, lineFor, monthToDate, type BeltChoice } from '@/components/student/BeltPicker';
import { Back, Block, cx, Empty, Head, k, Row, Sheet, Skeleton, Tag, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { beltLabel, plural } from '@/lib/format';
import type { Belt, Group, MyGroup, Progress, StudentCard } from '@/lib/types';
import { useApi } from '@/lib/useApi';

function date(iso: string | null) {
  return iso ? new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' }) : '—';
}

const MEMBERSHIP: Record<StudentCard['membership_status'], [string, 'ok' | 'bad' | 'default']> = {
  active: ['активен', 'ok'],
  expired: ['истёк', 'bad'],
  none: ['нет', 'default'],
};

export default function StudentCardPage() {
  const { id } = useParams<{ id: string }>();
  const card = useApi<StudentCard>(`/admin/students/${id}`);
  const [editBelt, setEditBelt] = useState<Progress | null>(null);
  const [editGroups, setEditGroups] = useState(false);
  const toast = useToast();
  const c = card.data;

  async function confirm(p: Progress) {
    try {
      await api(`/admin/students/${id}/belt`, {
        method: 'PUT',
        body: { discipline_code: p.discipline.code, belt_code: p.current_belt.code, stripes: p.stripes, belt_since: p.belt_since },
      });
      await card.reload();
      toast('Пояс подтверждён');
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Не удалось сохранить');
    }
  }

  if (card.error) {
    return (
      <View>
        <Back href="/admin/students" label="Ученики" />
        <Empty title="Ученик не найден">Возможно, ссылка устарела.</Empty>
      </View>
    );
  }

  return (
    <View>
      <Back href="/admin/students" label="Ученики" />
      {!c ? (
        <>
          <Skeleton h={34} w={240} />
          <Skeleton h={80} />
          <Skeleton h={120} />
        </>
      ) : (
        <>
          <Head
            title={c.profile.full_name}
            sub={
              <>
                <a href={`tel:${c.profile.phone}`} className={k.link}>{c.profile.phone}</a>
                {c.profile.age !== null && ` · ${c.profile.age} ${plural(c.profile.age, 'год', 'года', 'лет')}`}
                {!c.is_active && ' · отключён'}
              </>
            }
          />

          <div className={k.figures}>
            <div>
              <span className={k.num}>{c.training_hours}</span>
              <span className={k.tiny}>часов<br />на татами</span>
            </div>
            <div>
              <span className={k.num}>{c.attendance_pct === null ? '—' : <>{Math.round(c.attendance_pct)}<small>%</small></>}</span>
              <span className={k.tiny}>посещаемость</span>
            </div>
            <div>
              <span className={k.num} style={{ fontSize: 20, paddingTop: 8 }}>
                <Tag tone={MEMBERSHIP[c.membership_status][1]}>{MEMBERSHIP[c.membership_status][0]}</Tag>
              </span>
              <span className={k.tiny}>абонемент{c.membership_ends_at ? <><br />до {date(c.membership_ends_at)}</> : null}</span>
            </div>
          </div>

          {c.progress.length === 0 && (
            <Empty title="Пояс не указан">Добавьте ученика в группу — пояс появится по дисциплине группы.</Empty>
          )}
          {c.progress.map((p) => (
            <Block key={p.discipline.id} title={p.discipline.name}>
              <BeltBar code={p.current_belt.code} colorHex={p.current_belt.color_hex} name={p.current_belt.name} stripes={p.stripes} maxStripes={p.current_belt.max_stripes} size="lg" />
              <div className={k.blockH}>
                <span style={{ fontWeight: 600 }}>{beltLabel(p.current_belt.name, p.stripes, p.current_belt.max_stripes)}</span>
                {p.self_reported ? <Tag tone="warn">указан при регистрации</Tag> : p.is_default_belt ? <Tag>по умолчанию</Tag> : null}
              </div>
              <p className={cx(k.small, k.muted)}>
                С {date(p.belt_since)}
                {p.readiness_pct !== null && ` · готовность ${p.readiness_pct}% (${p.criteria.filter((x) => x.met).length} из ${p.criteria.length})`}
                {p.ready_for_promotion && ' · готов к аттестации'}
              </p>
              <div style={{ display: 'flex', gap: 8 }}>
                {p.self_reported && (
                  <button type="button" className={k.btn} onClick={() => confirm(p)}>
                    Подтвердить
                  </button>
                )}
                <button type="button" className={cx(k.btn, k.btnSec)} onClick={() => setEditBelt(p)}>
                  {p.self_reported ? 'Поправить' : 'Изменить пояс'}
                </button>
              </div>
            </Block>
          ))}

          <Block title="Группы" action={<button type="button" className={k.link} onClick={() => setEditGroups(true)}>Изменить</button>}>
            {c.groups.length ? (
              <div className={k.list}>
                {c.groups.map((g) => (
                  <Row key={g.id} title={g.name} sub={g.discipline.name} end={<span className={k.tiny}>с {date(g.joined_at)}</span>} />
                ))}
              </div>
            ) : (
              <Empty title="Без группы">Добавьте в группу — ученик увидит своё расписание и путь к поясу.</Empty>
            )}
          </Block>

          <Block title="Анкета">
            <div className={k.list}>
              <Row title="Дата рождения" end={<span className={k.small}>{date(c.profile.birth_date)}</span>} />
              <Row title="В клубе с" end={<span className={k.small}>{date(c.profile.join_date)}</span>} />
              <Row title="Экстренный контакт" end={<span className={k.small}>{c.profile.emergency_contact ?? <Tag tone="warn">не указан</Tag>}</span>} />
              {c.profile.about && <Row title="О себе" sub={c.profile.about} />}
            </div>
          </Block>

          {editBelt && (
            <BeltSheet
              studentId={id}
              progress={editBelt}
              age={ageFrom(c.profile.birth_date)}
              onClose={() => setEditBelt(null)}
              onSaved={async () => {
                setEditBelt(null);
                await card.reload();
                toast('Пояс сохранён');
              }}
            />
          )}
          <GroupsSheet
            open={editGroups}
            studentId={id}
            current={c.groups}
            onClose={() => setEditGroups(false)}
            onSaved={async () => {
              setEditGroups(false);
              await card.reload();
              toast('Группы сохранены');
            }}
          />
        </>
      )}
    </View>
  );
}

function BeltSheet({ studentId, progress, age, onClose, onSaved }: { studentId: string; progress: Progress; age: number | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const belts = useApi<Belt[]>(`/public/belts?discipline=${progress.discipline.code}`);
  const line = lineFor(belts.data ?? [], age);
  const [v, setV] = useState<BeltChoice>({ belt_code: progress.current_belt.code, stripes: progress.stripes, since: progress.belt_since.slice(0, 7) });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api(`/admin/students/${studentId}/belt`, {
        method: 'PUT',
        body: { discipline_code: progress.discipline.code, belt_code: v.belt_code, stripes: v.stripes, belt_since: monthToDate(v.since) },
      });
      await onSaved();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Не удалось сохранить');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open onClose={onClose}>
      <h2 className={k.h2}>{progress.discipline.name}: пояс</h2>
      {line.length ? <BeltPicker belts={line} value={v} onChange={setV} /> : <Skeleton h={160} />}
      {error && <p className={k.error} role="alert">{error}</p>}
      <button type="button" className={k.btn} disabled={busy || !line.length} onClick={save}>
        {busy ? 'Сохраняем…' : 'Сохранить'}
      </button>
    </Sheet>
  );
}

function GroupsSheet({ open, studentId, current, onClose, onSaved }: { open: boolean; studentId: string; current: MyGroup[]; onClose: () => void; onSaved: () => Promise<void> }) {
  const groups = useApi<Group[]>('/public/groups');
  const [picked, setPicked] = useState<Set<string> | null>(null);
  const sel = picked ?? new Set(current.map((g) => g.id));
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    try {
      await api(`/admin/students/${studentId}/groups`, { method: 'PUT', body: { group_ids: [...sel] } });
      setPicked(null);
      await onSaved();
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className={k.h2}>Группы</h2>
      <div style={{ display: 'grid', gap: 14 }}>
        {(groups.data ?? []).map((g) => (
          <label key={g.id} className={k.check}>
            <input
              type="checkbox"
              checked={sel.has(g.id)}
              onChange={(e) => {
                const n = new Set(sel);
                if (e.target.checked) n.add(g.id);
                else n.delete(g.id);
                setPicked(n);
              }}
            />
            <span>
              <b style={{ color: 'var(--text)' }}>{g.name}</b>
              <br />
              {g.discipline.name}
            </span>
          </label>
        ))}
      </div>
      <button type="button" className={k.btn} disabled={busy} onClick={save}>
        {busy ? 'Сохраняем…' : 'Сохранить'}
      </button>
    </Sheet>
  );
}
