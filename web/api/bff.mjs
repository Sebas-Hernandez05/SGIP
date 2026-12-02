import crypto from 'node:crypto';

const ALLOWED_METHODS = new Set(['GET', 'POST', 'PATCH', 'DELETE', 'OPTIONS']);
const STRIPPED_REQUEST_HEADERS = new Set([
  'host',
  'connection',
  'content-length',
  'x-sgip-canal-firma',
  'x-sgip-canal-ts',
  'x-sgip-qa-canal',
]);

function allowedOrigins(env) {
  return String(env.ALLOWED_WEB_ORIGIN || '')
    .split(',')
    .map((s) => s.trim().replace(/\/+$/, ''))
    .filter(Boolean);
}

function resolveOrigin(req, method, allowed) {
  const rawOrigin = req.headers.origin;
  if (typeof rawOrigin === 'string' && rawOrigin.length > 0) {
    const clean = rawOrigin.replace(/\/+$/, '');
    return allowed.includes(clean) ? clean : null;
  }
  if (method !== 'GET') return null;

  const referer = req.headers.referer;
  if (typeof referer === 'string' && referer.length > 0) {
    try {
      const refOrigin = new URL(referer).origin;
      if (allowed.includes(refOrigin)) return refOrigin;
    } catch {
      return null;
    }
  }
  const fetchSite = req.headers['sec-fetch-site'];
  if (fetchSite === 'same-origin' && allowed.length > 0) {
    return allowed[0];
  }
  return null;
}

function resolveTargetPath(rawUrl) {
  const parsed = new URL(rawUrl || '/', 'https://bff.local');
  const rewritePath = parsed.searchParams.get('__sgip_path');
  let forwardPath = parsed.pathname;
  if (rewritePath) {
    parsed.searchParams.delete('__sgip_path');
    forwardPath = `/api/v1/${rewritePath.replace(/^\/+/, '')}`;
  }
  if (!forwardPath.startsWith('/api/v1')) {
    return null;
  }
  const qs = parsed.searchParams.toString();
  return qs ? `${forwardPath}?${qs}` : forwardPath;
}

async function readBody(req) {
  if (req.method === 'GET' || req.method === 'HEAD' || req.method === 'OPTIONS') {
    return undefined;
  }
  if (Buffer.isBuffer(req.body)) return req.body;
  if (typeof req.body === 'string') return Buffer.from(req.body, 'utf8');
  const chunks = [];
  for await (const chunk of req) {
    chunks.push(typeof chunk === 'string' ? Buffer.from(chunk) : chunk);
  }
  return chunks.length > 0 ? Buffer.concat(chunks) : undefined;
}

export function createBffHandler(env = process.env, fetchImpl = globalThis.fetch) {
  return async function handler(req, res) {
    const method = String(req.method || 'GET').toUpperCase();
    if (!ALLOWED_METHODS.has(method)) {
      res.statusCode = 405;
      res.setHeader('Cache-Control', 'no-store');
      res.end(JSON.stringify({ detail: 'Método no permitido.' }));
      return;
    }

    const backendBase = String(env.BACKEND_API_URL || '').trim().replace(/\/+$/, '');
    const secret = String(env.SGIP_WEB_CANAL_SECRET || '');
    const allowed = allowedOrigins(env);
    if (!backendBase || secret.length < 32 || allowed.length === 0) {
      res.statusCode = 503;
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Cache-Control', 'no-store');
      res.end(JSON.stringify({ detail: 'El canal web no está configurado.' }));
      return;
    }

    const origin = resolveOrigin(req, method, allowed);
    if (!origin) {
      res.statusCode = 403;
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Cache-Control', 'no-store');
      res.end(JSON.stringify({ detail: 'El acceso no está permitido en este canal.' }));
      return;
    }

    const targetPath = resolveTargetPath(req.url);
    if (!targetPath) {
      res.statusCode = 404;
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Cache-Control', 'no-store');
      res.end(JSON.stringify({ detail: 'Ruta no encontrada.' }));
      return;
    }

    const ts = Math.floor(Date.now() / 1000).toString();
    const sig = crypto
      .createHmac('sha256', secret)
      .update(`web:${ts}:${origin}:${method}:${targetPath}`)
      .digest('hex');

    const forwardHeaders = new Headers();
    for (const [rawKey, rawVal] of Object.entries(req.headers || {})) {
      const key = rawKey.toLowerCase();
      if (STRIPPED_REQUEST_HEADERS.has(key) || rawVal == null) continue;
      if (Array.isArray(rawVal)) {
        for (const v of rawVal) forwardHeaders.append(rawKey, v);
      } else {
        forwardHeaders.set(rawKey, String(rawVal));
      }
    }
    forwardHeaders.set('X-SGIP-Canal', 'web');
    forwardHeaders.set('Origin', origin);
    forwardHeaders.set('X-SGIP-Canal-Ts', ts);
    forwardHeaders.set('X-SGIP-Canal-Firma', sig);

    const body = await readBody(req);
    const upstream = await fetchImpl(`${backendBase}${targetPath}`, {
      method,
      headers: forwardHeaders,
      body,
      redirect: 'manual',
    });

    res.statusCode = upstream.status;
    const setCookies = typeof upstream.headers.getSetCookie === 'function'
      ? upstream.headers.getSetCookie()
      : [];
    for (const [k, v] of upstream.headers.entries()) {
      if (k.toLowerCase() === 'set-cookie' || k.toLowerCase() === 'transfer-encoding') continue;
      res.setHeader(k, v);
    }
    if (setCookies.length > 0) {
      res.setHeader('Set-Cookie', setCookies);
    }

    const buf = Buffer.from(await upstream.arrayBuffer());
    res.end(buf);
  };
}

export default createBffHandler();
