'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ageFrom, BeltPicker, lineFor, monthToDate, type BeltChoice } from '@/components/student/BeltPicker';
import { Back, cx, Head, k, useToast, View } from '@/components/student/kit';
import { api, ApiError } from '@/lib/api';
import type { Belt, Discipline, Group } from '@/lib/types';
import { clearApiCache, useApi } from '@/lib/useApi';

/**
 * Тренер добавляет ученика сам — например, того, у кого нет смартфона,
 * или ребёнка, пока нет родительского доступа (этап 15).
 * Пароль сервер выдаёт временный — тренер передаёт его ученику.
 */
export default function NewStudentPage() {
  const toast = useToast();
  const groups = useApi<Group[]>('/public/groups');
  const disciplines = useApi<Discipline[]>('/public/disciplines');
  const [form, setForm] = useState({ full_name: '', phone: '', birth_date: '', emergency_contact: '', consent: false });
  const [groupIds, setGroupIds] = useState<Set<string>>(new Set());
  const [disc, setDisc] = useState<string | null>(null);
  const [choice, setChoice] = useState<BeltChoice>({ belt_code: '', stripes: 0, since: '' });
  const belts = useApi<Belt[]>(disc ? `/public/belts?discipline=${disc}` : null);
  const line = lineFor(belts.data ?? [], ageFrom(form.birth_date));
  const beltCode = line.find((b) => b.code === choice.belt_code)?.code ?? line[0]?.code;

  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [done, setDone] = useState<{ id: string; temp_password: string | null } | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const out = await api<{ id: string; temp_password: string | null }>('/admin/students', {
        method: 'POST',
        body: {
          full_name: form.full_name,
          phone: form.phone,
          birth_date: form.birth_date || null,
          emergency_contact: form.emergency_contact || null,
          consent: form.consent,
          group_ids: [...groupIds],
          ...(disc && beltCode ? { discipline_code: disc, belt_code: beltCode, stripes: choice.stripes, belt_since: monthToDate(choice.since) } : {}),
        },
      });
      clearApiCache();
      setDone(out);
      toast('Ученик добавлен');
    } catch (err) {
      if (err instanceof ApiError) setErrors({ ...(err.fields ?? {}), _: err.message });
      else setErrors({ _: 'Сервер недоступен. Попробуйте позже' });
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <View>
        <Head title="Ученик добавлен" sub={form.full_name} />
        {done.temp_password && (
          <div className={cx(k.card, k.cardAcc)}>
            <p className={k.small}>Временный пароль — передайте ученику. Больше он нигде не покажется.</p>
            <p className={k.num} style={{ fontSize: 40, letterSpacing: '0.08em' }}>{done.temp_password}</p>
            <p className={k.tiny}>Вход: телефон {form.phone} и этот пароль.</p>
          </div>
        )}
        <Link href={`/admin/students/${done.id}`} className={k.btn}>Открыть карточку</Link>
        <Link href="/admin/students" className={cx(k.btn, k.btnSec)}>К списку учеников</Link>
      </View>
    );
  }

  const input = (name: keyof typeof form, label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <div className={k.field}>
      <label htmlFor={`n-${name}`}>{label}</label>
      <input
        id={`n-${name}`}
        className={cx(k.input, errors[name] && k.invalid)}
        value={form[name] as string}
        onChange={(e) => setForm({ ...form, [name]: e.target.value })}
        {...props}
      />
      {errors[name] && <span className={k.error}>{errors[name]}</span>}
    </div>
  );

  return (
    <View>
      <Back href="/admin/students" label="Ученики" />
      <Head title="Новый ученик" sub="Пароль для входа выдадим временный" />
      <form onSubmit={submit} noValidate style={{ display: 'grid', gap: 18 }}>
        {input('full_name', 'Имя и фамилия', { autoComplete: 'off' })}
        {input('phone', 'Телефон', { type: 'tel', placeholder: '+7 777 000 00 00' })}
        {input('birth_date', 'Дата рождения', { type: 'date' })}
        {input('emergency_contact', 'Экстренный контакт', { placeholder: 'Мама, +7 701 000 00 00' })}

        <div className={k.field}>
          <span className={k.cap}>Группы</span>
          <div style={{ display: 'grid', gap: 12 }}>
            {(groups.data ?? []).map((g) => (
              <label key={g.id} className={k.check}>
                <input
                  type="checkbox"
                  checked={groupIds.has(g.id)}
                  onChange={(e) => {
                    const n = new Set(groupIds);
                    if (e.target.checked) n.add(g.id);
                    else n.delete(g.id);
                    setGroupIds(n);
                  }}
                />
                <span>{g.name}</span>
              </label>
            ))}
          </div>
        </div>

        <div className={k.field}>
          <span className={k.cap}>Пояс (необязательно)</span>
          <div className={k.chips}>
            <button type="button" className={k.chip} aria-pressed={disc === null} onClick={() => setDisc(null)}>
              Не указывать
            </button>
            {(disciplines.data ?? []).map((d) => (
              <button key={d.id} type="button" className={k.chip} aria-pressed={disc === d.code} onClick={() => setDisc(d.code)}>
                {d.name}
              </button>
            ))}
          </div>
        </div>
        {disc && line.length > 0 && <BeltPicker belts={line} value={{ ...choice, belt_code: beltCode ?? '' }} onChange={setChoice} />}

        <label className={k.check}>
          <input type="checkbox" checked={form.consent} onChange={(e) => setForm({ ...form, consent: e.target.checked })} />
          <span>Ученик (или родитель) согласен на обработку персональных данных</span>
        </label>
        {errors.consent && <span className={k.error}>{errors.consent}</span>}
        {errors._ && <p className={k.error} role="alert">{errors._}</p>}

        <button type="submit" className={k.btn} disabled={busy || !form.consent}>
          {busy ? 'Сохраняем…' : 'Добавить ученика'}
        </button>
      </form>
    </View>
  );
}
