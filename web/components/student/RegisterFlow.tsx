'use client';

import { useState } from 'react';
import { ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { Belt, Discipline } from '@/lib/types';
import { useApi } from '@/lib/useApi';
import { ageFrom, BeltPicker, lineFor, monthToDate, type BeltChoice } from './BeltPicker';
import { cx, k } from './kit';
import { Ladder } from './Ladder';
import f from './auth.module.css';

type Account = { full_name: string; phone: string; password: string; birth_date: string; consent: boolean };
const ACCOUNT_FIELDS = ['full_name', 'phone', 'password', 'birth_date', 'consent'];

/**
 * Регистрация в 4 шага (прототип v2.2, reg1–reg4).
 * Пояс со слов ученика засчитывается сразу; тренер видит пометку и может поправить.
 */
export function RegisterFlow({ onLogin }: { onLogin: () => void }) {
  const { register } = useAuth();
  const [step, setStep] = useState(1);
  const [acc, setAcc] = useState<Account>({ full_name: '', phone: '', password: '', birth_date: '', consent: false });
  const [disc, setDisc] = useState<string | null>(null);
  const [experienced, setExperienced] = useState(false);
  const [choice, setChoice] = useState<BeltChoice>({ belt_code: '', stripes: 0, since: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const disciplines = useApi<Discipline[]>('/public/disciplines');
  const belts = useApi<Belt[]>(disc ? `/public/belts?discipline=${disc}` : null);
  const line = lineFor(belts.data ?? [], ageFrom(acc.birth_date));
  const chosen = experienced ? (line.find((b) => b.code === choice.belt_code) ?? line[0]) : line[0];
  const stripes = experienced && chosen ? Math.min(choice.stripes, chosen.max_stripes) : 0;
  const next = chosen ? (line.find((b) => b.order_index > chosen.order_index) ?? null) : null;
  const discName = disciplines.data?.find((d) => d.code === disc)?.name;

  function checkAccount(): boolean {
    const e: Record<string, string> = {};
    if (acc.full_name.trim().length < 2) e.full_name = 'Укажите имя и фамилию';
    if (acc.phone.replace(/\D/g, '').length < 10) e.phone = 'Укажите телефон';
    if (acc.password.length < 8) e.password = 'Минимум 8 символов';
    if (!acc.consent) e.consent = 'Без согласия регистрация невозможна';
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await register({
        full_name: acc.full_name,
        phone: acc.phone,
        password: acc.password,
        birth_date: acc.birth_date || undefined,
        consent: acc.consent,
        discipline_code: disc ?? undefined,
        belt_code: experienced && chosen ? chosen.code : undefined,
        stripes: experienced ? stripes : 0,
        belt_since: experienced ? monthToDate(choice.since) : undefined,
      });
    } catch (e) {
      if (e instanceof ApiError) {
        const fields = e.fields ?? {};
        setErrors(fields);
        setError(e.message);
        // Ошибка в полях аккаунта (занятый телефон, пароль) — возвращаем на первый шаг.
        if (Object.keys(fields).some((x) => ACCOUNT_FIELDS.includes(x)) || e.status === 409) setStep(1);
      } else {
        setError('Сервер недоступен. Попробуйте позже');
      }
    } finally {
      setBusy(false);
    }
  }

  const dots = (
    <div className={f.dots} aria-label={`Шаг ${step} из 4`}>
      {[1, 2, 3, 4].map((i) => (
        <i key={i} className={i <= step ? f.dotOn : ''} />
      ))}
    </div>
  );
  const back = step > 1 && (
    <button type="button" className={k.back} onClick={() => setStep(step - 1)}>
      ‹ Назад
    </button>
  );

  return (
    <div className={f.card}>
      {back}
      {dots}

      {step === 1 && (
        <>
          <h1 className={f.title}>Добро пожаловать в KTT</h1>
          <p className={f.sub}>Шаг 1 из 4 · аккаунт</p>
          <form
            className={f.form}
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              if (checkAccount()) setStep(2);
            }}
          >
            <Input name="full_name" label="Имя и фамилия" autoComplete="name" value={acc.full_name} onChange={(v) => setAcc({ ...acc, full_name: v })} error={errors.full_name} />
            <Input name="phone" label="Телефон" type="tel" autoComplete="tel" placeholder="+7 777 000 00 00" value={acc.phone} onChange={(v) => setAcc({ ...acc, phone: v })} error={errors.phone} />
            <Input name="password" label="Пароль" type="password" autoComplete="new-password" hint="Минимум 8 символов" value={acc.password} onChange={(v) => setAcc({ ...acc, password: v })} error={errors.password} />
            <Input name="birth_date" label="Дата рождения" type="date" hint="До 16 лет — детская линейка поясов" value={acc.birth_date} onChange={(v) => setAcc({ ...acc, birth_date: v })} error={errors.birth_date} />
            <label className={f.consent}>
              <input type="checkbox" checked={acc.consent} onChange={(e) => setAcc({ ...acc, consent: e.target.checked })} />
              <span>Согласен на обработку персональных данных</span>
            </label>
            {errors.consent && <span className={f.error}>{errors.consent}</span>}
            {error && <p className={f.error} role="alert">{error}</p>}
            <button type="submit" className={k.btn}>Далее</button>
          </form>
        </>
      )}

      {step === 2 && (
        <>
          <h1 className={f.title}>Чем занимаетесь</h1>
          <p className={f.sub}>Шаг 2 из 4 · можно выбрать одно, остальное добавит тренер</p>
          <div className={f.opts} role="radiogroup" aria-label="Дисциплина">
            {(disciplines.data ?? []).map((d) => (
              <button key={d.id} type="button" role="radio" aria-checked={disc === d.code} className={f.opt} onClick={() => setDisc(d.code)}>
                <span className={f.radio} />
                <span>
                  <b>{d.name}</b>
                  {d.description && <span className={f.optSub}>{d.description}</span>}
                </span>
              </button>
            ))}
          </div>
          <button type="button" className={k.btn} disabled={!disc} onClick={() => setStep(3)}>
            Далее
          </button>
        </>
      )}

      {step === 3 && (
        <>
          <h1 className={f.title}>Ваш опыт</h1>
          <p className={f.sub}>Шаг 3 из 4 · тренер сможет поправить</p>
          <div className={f.opts} role="radiogroup" aria-label="Опыт">
            <button type="button" role="radio" aria-checked={!experienced} className={f.opt} onClick={() => setExperienced(false)}>
              <span className={f.radio} />
              <span><b>Я новичок</b><span className={f.optSub}>Начинаю с первого {line[0]?.max_stripes === 0 ? 'уровня' : 'пояса'}</span></span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={experienced}
              className={f.opt}
              onClick={() => {
                setExperienced(true);
                if (!choice.belt_code && line[0]) setChoice({ ...choice, belt_code: line[0].code });
              }}
            >
              <span className={f.radio} />
              <span><b>Уже занимаюсь</b><span className={f.optSub}>Укажу {line[0]?.max_stripes === 0 ? 'уровень' : 'пояс и страйпы'}</span></span>
            </button>
          </div>
          {experienced && line.length > 0 && <BeltPicker belts={line} value={{ ...choice, belt_code: chosen?.code ?? '' }} onChange={setChoice} />}
          <button type="button" className={k.btn} disabled={!line.length} onClick={() => setStep(4)}>
            Далее
          </button>
        </>
      )}

      {step === 4 && chosen && (
        <>
          <h1 className={f.title}>Ваш путь готов</h1>
          <p className={f.sub}>Шаг 4 из 4 · {discName} · построили по вашим ответам</p>
          <Ladder belt={chosen} stripes={stripes} next={next} doneLabel="до регистрации" />
          <p className={cx(k.small, k.muted)}>
            {experienced
              ? 'Пояс засчитаем сразу. Тренер увидит пометку «указан при регистрации» и подтвердит.'
              : 'Каждая тренировка с отметкой приближает к следующей ступени.'}
          </p>
          {error && <p className={f.error} role="alert">{error}</p>}
          <button type="button" className={k.btn} disabled={busy} onClick={submit}>
            {busy ? 'Минуту…' : 'Зарегистрироваться'}
          </button>
        </>
      )}

      <button type="button" className={f.switch} onClick={onLogin} disabled={busy}>
        Уже есть аккаунт — войти
      </button>
    </div>
  );
}

function Input({
  name,
  label,
  hint,
  error,
  value,
  onChange,
  ...rest
}: {
  name: string;
  label: string;
  hint?: string;
  error?: string;
  value: string;
  onChange: (v: string) => void;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'onChange' | 'value'>) {
  return (
    <div className={f.field}>
      <label className={f.label} htmlFor={`r-${name}`}>{label}</label>
      <input
        id={`r-${name}`}
        name={name}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={cx(f.input, error && f.invalid)}
        aria-invalid={Boolean(error)}
        {...rest}
      />
      {error ? <span className={f.error}>{error}</span> : hint && <span className={f.hint}>{hint}</span>}
    </div>
  );
}
