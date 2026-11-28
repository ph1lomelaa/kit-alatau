'use client';

import { useState } from 'react';
import { Block, cx, Head, k, Row, Sheet, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clearApiCache } from '@/lib/useApi';

const ROLE = { owner: 'владелец', trainer: 'тренер', student: 'ученик' } as const;

export default function AdminMore() {
  const { me, logout } = useAuth();
  const [staff, setStaff] = useState(false);
  const isOwner = me?.user.role === 'owner';

  return (
    <View>
      <Head title="Ещё" sub={me ? `${me.user.full_name} · ${ROLE[me.user.role]}` : undefined} />

      <Block title="Команда">
        <div className={k.list}>
          {isOwner ? (
            <Row title="Добавить тренера" sub="Тренер увидит учеников и сможет отмечать" onClick={() => setStaff(true)} />
          ) : (
            <Row title="Тренеров добавляет владелец" sub="Обратитесь к владельцу клуба" />
          )}
        </div>
      </Block>

      <Block title="Скоро">
        <div className={k.list}>
          <Row title="Аттестации" sub="Готовые к поясу, события аттестации — этап 14" />
          <Row title="Касса и абонементы" sub="Оплаты на ресепшене, должники — этап 11" />
          <Row title="Статистика и заявки с сайта" sub="Деньги, люди, посещаемость — этап 17" />
        </div>
      </Block>

      <Block title="Перейти">
        <div className={k.list}>
          <Row title="Сайт клуба" href="/" />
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

      <StaffSheet open={staff} onClose={() => setStaff(false)} />
    </View>
  );
}

function StaffSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setErrors({});
    try {
      await api('/admin/staff', {
        method: 'POST',
        body: { full_name: String(f.get('full_name')), phone: String(f.get('phone')), password: String(f.get('password')) },
      });
      onClose();
      toast('Тренер добавлен — он может войти по телефону и паролю');
    } catch (err) {
      if (err instanceof ApiError) setErrors({ ...(err.fields ?? {}), _: err.message });
      else setErrors({ _: 'Сервер недоступен' });
    } finally {
      setBusy(false);
    }
  }

  const field = (name: string, label: string, type = 'text') => (
    <div className={k.field}>
      <label htmlFor={`s-${name}`}>{label}</label>
      <input id={`s-${name}`} name={name} type={type} className={cx(k.input, errors[name] && k.invalid)} autoComplete="off" />
      {errors[name] && <span className={k.error}>{errors[name]}</span>}
    </div>
  );

  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className={k.h2}>Новый тренер</h2>
      <form onSubmit={submit} noValidate style={{ display: 'grid', gap: 14 }}>
        {field('full_name', 'Имя и фамилия')}
        {field('phone', 'Телефон', 'tel')}
        {field('password', 'Пароль (минимум 8 символов)', 'text')}
        {errors._ && <p className={k.error} role="alert">{errors._}</p>}
        <button type="submit" className={k.btn} disabled={busy}>
          {busy ? 'Сохраняем…' : 'Добавить'}
        </button>
      </form>
    </Sheet>
  );
}
