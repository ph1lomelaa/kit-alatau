/**
 * Прокси /api/* → FastAPI (вместо rewrite в next.config).
 *
 * Rewrite на внешний адрес не передаёт API адрес клиента: FastAPI видел всех
 * пользователей как один IP контейнера web, и рейт-лимит входа делился на
 * весь клуб. Сервер Next выставляет X-Forwarded-For по адресу сокета до того,
 * как запрос попадает сюда, — обработчик просто передаёт заголовки дальше.
 */
import type { NextRequest } from 'next/server';

const API = process.env.API_INTERNAL_URL ?? 'http://localhost:8000';

// Заголовки соединения не пересылаем: их выставляет сам fetch.
const HOP = ['host', 'connection', 'content-length', 'transfer-encoding', 'keep-alive', 'upgrade'];

export const dynamic = 'force-dynamic';

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const target = `${API}/${path.map(encodeURIComponent).join('/')}${req.nextUrl.search}`;

  const headers = new Headers(req.headers);
  HOP.forEach((h) => headers.delete(h));
  const hasBody = req.method !== 'GET' && req.method !== 'HEAD';

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: req.method,
      headers,
      body: hasBody ? await req.arrayBuffer() : undefined,
      redirect: 'manual',
      cache: 'no-store',
    });
  } catch {
    return Response.json({ detail: 'Сервер недоступен. Попробуйте позже' }, { status: 502 });
  }

  const out = new Headers();
  upstream.headers.forEach((value, key) => {
    // fetch уже распаковал тело — длина и сжатие больше не верны; куки — отдельно ниже.
    if (!['content-encoding', 'content-length', 'transfer-encoding', 'connection', 'set-cookie'].includes(key)) {
      out.set(key, value);
    }
  });
  for (const cookie of upstream.headers.getSetCookie()) out.append('set-cookie', cookie);

  return new Response(upstream.status === 204 || upstream.status === 304 ? null : upstream.body, {
    status: upstream.status,
    headers: out,
  });
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
