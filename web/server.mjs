import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { createBffHandler } from './api/bff.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.join(__dirname, 'dist');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.json': 'application/json; charset=utf-8',
};

const STRIPPED_MOBILE_HEADERS = new Set([
  'host',
  'connection',
  'content-length',
  'x-sgip-canal-firma',
  'x-sgip-canal-ts',
  'x-sgip-qa-canal',
]);

async function forwardMobileRequest(req, res, backendBase) {
  const chunks = [];
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    for await (const c of req) chunks.push(typeof c === 'string' ? Buffer.from(c) : c);
  }
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers || {})) {
    if (STRIPPED_MOBILE_HEADERS.has(k.toLowerCase()) || v == null) continue;
    headers.set(k, Array.isArray(v) ? v.join(', ') : String(v));
  }
  const upstream = await fetch(`${backendBase}${req.url}`, {
    method: req.method,
    headers,
    body: chunks.length > 0 ? Buffer.concat(chunks) : undefined,
    redirect: 'manual',
  });
  res.statusCode = upstream.status;
  for (const [k, v] of upstream.headers.entries()) {
    if (k.toLowerCase() === 'transfer-encoding') continue;
    res.setHeader(k, v);
  }
  res.end(Buffer.from(await upstream.arrayBuffer()));
}

export function createSameOriginServer(env = process.env, distDir = DIST_DIR) {
  const bff = createBffHandler(env);
  const backendBase = String(env.BACKEND_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

  return http.createServer(async (req, res) => {
    try {
      const reqUrl = String(req.url || '/');
      const pathname = reqUrl.split('?')[0];
      if (pathname === '/api/v1/salud' && req.method === 'GET') {
        const upstream = await fetch(`${backendBase}/api/v1/salud`, {
          headers: { 'X-Forwarded-Proto': 'https' },
          signal: AbortSignal.timeout(3000),
          redirect: 'manual',
        });
        res.statusCode = upstream.status;
        res.setHeader('Content-Type', 'application/json');
        res.setHeader('Cache-Control', 'no-store');
        res.end(Buffer.from(await upstream.arrayBuffer()));
        return;
      }
      if (pathname.startsWith('/api/v1')) {
        const canal = String(req.headers['x-sgip-canal'] || '').toLowerCase();
        if (canal === 'movil') {
          await forwardMobileRequest(req, res, backendBase);
          return;
        }
        await bff(req, res);
        return;
      }

      const rel = pathname === '/' ? 'index.html' : pathname.replace(/^\/+/, '');
      const resolved = path.resolve(distDir, rel);
      const relative = path.relative(path.resolve(distDir), resolved);
      const target = relative.startsWith('..') || path.isAbsolute(relative)
        ? path.join(distDir, 'index.html') : resolved;
      try {
        const data = await fs.readFile(target);
        const ext = path.extname(target).toLowerCase();
        res.statusCode = 200;
        res.setHeader('Content-Type', MIME_TYPES[ext] || 'application/octet-stream');
        res.end(data);
      } catch {
        try {
          const html = await fs.readFile(path.join(distDir, 'index.html'));
          res.statusCode = 200;
          res.setHeader('Content-Type', 'text/html; charset=utf-8');
          res.end(html);
        } catch {
          res.statusCode = 404;
          res.end('Not found');
        }
      }
    } catch {
      if (res.headersSent) {
        res.destroy();
        return;
      }
      res.statusCode = 503;
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Cache-Control', 'no-store');
      res.end(JSON.stringify({ detail: 'El servicio no está disponible. Intenta más tarde.' }));
    }
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT || 3000);
  createSameOriginServer().listen(port, '0.0.0.0', () => {
    console.log(`SGIP same-origin BFF listening on :${port}`);
  });
}
