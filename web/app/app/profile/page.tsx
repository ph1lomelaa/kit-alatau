'use client';

import { useState } from 'react';
import { BeltBar } from '@/components/ui/Belt';
import { Back, Block, cx, Empty, k, Row, Sheet, Skeleton, Tag, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { beltLabel } from '@/lib/format';
import type { MyGroup, MyProfile, Progress } from '@/lib/types';
import { clearApiCache, useApi } from '@/lib/useApi';
import p from './profile.module.css';

function date(iso: string | null) {
  return iso ? new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' }) : '—';
}

export default function ProfilePage() {
  const { logout, refreshMe } = useAuth();
  const profile = useApi<MyProfile>('/me/profile');
  const progress = useApi<Progress[]>('/me/progress');
  const groups = useApi<MyGroup[]>('/me/groups');
  const [editing, setEditing] = useState(false);

  const me = profile.data;
  const belt = progress.data?.[0];

  return (
    <View>
      <Back href="/app" label="Главная" />

      <div className={cx(k.card, k.cardInk, p.member)}>
        <span className={p.club}>Kazakhstan Top Team</span>
        {me ? <h1 className={k.h2}>{me.full_name}</h1> : <Skeleton h={24} w={200} />}
        {belt ? (
          <>
            <span className={p.beltName}>{beltLabel(belt.current_belt.name, belt.stripes, belt.current_belt.max_stripes)}</span>
            <span className={p.belt}>
              <BeltBar code={belt.current_belt.code} colorHex={belt.current_belt.color_hex} name={belt.current_belt.name} stripes={belt.stripes} maxStripes={belt.current_belt.max_stripes} size="xs" />
            </span>
          </>
        ) : (
          <span className={p.beltName}>Пояс появится с группой</span>
        )}
        <span className={p.since}>В клубе с {date(me?.join_date ?? null)}</span>
      </div>

      <Block title="Мои группы">
        {groups.loading ? (
          <Skeleton h={56} />
        ) : groups.data?.length ? (
          <div className={k.list}>
            {groups.data.map((g) => (
              <Row key={g.id} title={g.name} sub={`${g.discipline.name}${g.trainer_name ? ` · тренер ${g.trainer_name}` : ''}`} end={<span className={k.tiny}>с {date(g.joined_at)}</span>} />
            ))}
          </div>
        ) : (
          <Empty title="Пока ни одной группы">Тренер добавит вас после первой тренировки.</Empty>
        )}
      </Block>

      <Block title="Абонемент">
        <Empty title="Абонемент оформляет тренер">
          Оплата на ресепшене: наличные, карта или перевод. Срок и остаток дней появятся здесь.
        </Empty>
      </Block>

      <Block title="Обо мне" action={me && <button type="button" className={k.link} onClick={() => setEditing(true)}>Изменить</button>}>
        <div className={k.list}>
          <Row title="Телефон" end={<span className={k.small}>{me?.phone ?? '—'}</span>} />
          <Row title="Дата рождения" end={<span className={k.small}>{date(me?.birth_date ?? null)}</span>} />
          <Row title="Экстренный контакт" end={<span className={k.small}>{me?.emergency_contact ?? <Tag tone="warn">не указан</Tag>}</span>} />
          {me?.about && <Row title="О себе" sub={me.about} />}
        </div>
      </Block>

      <button
        type="button"
        className={cx(k.btn, k.btnOut)}
        onClick={() => {
          clearApiCache();
          void logout();
        }}
      >
        Выйти
      </button>

      {me && (
        <EditSheet
          open={editing}
          me={me}
          onClose={() => setEditing(false)}
          onSaved={async () => {
            setEditing(false);
            await Promise.all([profile.reload(), refreshMe()]);
          }}
        />
      )}
    </View>
  );
}

function EditSheet({ open, me, onClose, onSaved }: { open: boolean; me: MyProfile; onClose: () => void; onSaved: () => Promise<void> }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setErrors({});
    try {
      await api('/me/profile', {
        method: 'PATCH',
        body: {
          full_name: String(f.get('full_name')),
          birth_date: String(f.get('birth_date')) || null,
          emergency_contact: String(f.get('emergency_contact')),
          about: String(f.get('about')),
        },
      });
      await onSaved();
      toast('Профиль сохранён');
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fields ?? { _: err.message });
      else setErrors({ _: 'Сервер недоступен. Попробуйте позже' });
    } finally {
      setBusy(false);
    }
  }

  const field = (name: keyof MyProfile, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <div className={k.field}>
      <label htmlFor={`p-${name}`}>{label}</label>
      <input id={`p-${name}`} name={name} defaultValue={(me[name] as string) ?? ''} className={cx(k.input, errors[name] && k.invalid)} {...props} />
      {errors[name] && <span className={k.error}>{errors[name]}</span>}
    </div>
  );

  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className={k.h2}>Обо мне</h2>
      <form onSubmit={submit} style={{ display: 'grid', gap: 14 }} noValidate>
        {field('full_name', 'Имя и фамилия', { autoComplete: 'name', required: true })}
        {field('birth_date', 'Дата рождения', { type: 'date' })}
        {field('emergency_contact', 'Экстренный контакт', { placeholder: 'Мама, +7 701 000 00 00' })}
        <div className={k.field}>
          <label htmlFor="p-about">О себе</label>
          <textarea id="p-about" name="about" defaultValue={me.about ?? ''} className={k.input} placeholder="Цель, травмы, опыт — тренер увидит это в карточке" />
        </div>
        {errors._ && <p className={k.error} role="alert">{errors._}</p>}
        <button type="submit" className={k.btn} disabled={busy}>
          {busy ? 'Сохраняем…' : 'Сохранить'}
        </button>
      </form>
    </Sheet>
  );
}
