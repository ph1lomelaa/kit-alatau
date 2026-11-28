/**
 * Клиент к FastAPI.
 *
 * Access-токен живёт 15 минут и хранится в памяти, а не в localStorage:
 * XSS не должен уносить сессию. Refresh лежит в httpOnly-куке, поэтому
 * восстановление после перезагрузки страницы делает сервер, а не JS.
 */

// В браузере — относительный /api (прокси в next.config.mjs), на сервере —
// прямой адрес контейнера: у серверного fetch нет «своего» хоста.
export const API_URL =
  typeof window === 'undefined'
    ? (process.env.API_INTERNAL_URL ?? 'http://localhost:8000')
    : '/api';

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function getAccessToken() {
  return accessToken;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly fields?: Record<string, string>,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type ValidationItem = { loc?: (string | number)[]; msg?: string };

/** FastAPI отдаёт 422 списком по полям — раскладываем его для формы. */
function parseError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;

  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    for (const item of detail as ValidationItem[]) {
      const field = item.loc?.[item.loc.length - 1];
      if (typeof field === 'string' && item.msg) {
        fields[field] = item.msg.replace(/^Value error,\s*/, '');
      }
    }
    const first = Object.values(fields)[0] ?? 'Проверьте заполнение полей';
    return new ApiError(status, first, fields);
  }

  if (typeof detail === 'string') return new ApiError(status, detail);
  return new ApiError(status, 'Что-то пошло не так. Попробуйте ещё раз');
}

/** Один общий обмен refresh на access: параллельные запросы ждут одну попытку. */
async function refreshAccessToken(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${API_URL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
      });
      if (!res.ok) {
        accessToken = null;
        return false;
      }
      accessToken = ((await res.json()) as { access_token: string }).access_token;
      return true;
    } catch {
      accessToken = null;
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

type RequestOptions = Omit<RequestInit, 'body'> & {
  body?: unknown;
  /** Не пытаться обновить токен — иначе на самом /auth/refresh будет рекурсия. */
  skipRefresh?: boolean;
};

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, skipRefresh, headers, ...rest } = options;

  const send = async () => {
    const h = new Headers(headers);
    if (body !== undefined) h.set('Content-Type', 'application/json');
    if (accessToken) h.set('Authorization', `Bearer ${accessToken}`);

    return fetch(`${API_URL}${path}`, {
      ...rest,
      headers: h,
      credentials: 'include',
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  };

  let res = await send();

  if (res.status === 401 && !skipRefresh && (await refreshAccessToken())) {
    res = await send();
  }

  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    throw parseError(res.status, payload);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/**
 * Запрос для серверных компонентов витрины.
 *
 * Витрина статическая, и падение API не должно ронять страницу целиком:
 * вместо ошибки возвращаем запасное значение и продолжаем рендер.
 */
export async function fetchPublic<T>(path: string, fallback: T, revalidate = 3600): Promise<T> {
  try {
    const res = await fetch(`${API_URL}${path}`, { next: { revalidate } });
    if (!res.ok) return fallback;
    return (await res.json()) as T;
  } catch {
    return fallback;
  }
}
