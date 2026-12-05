import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

import { createBffHandler } from '../api/bff.mjs';
import { createSameOriginServer } from '../server.mjs';

const SECRET = 'bff-test-secret-with-at-least-32-characters-001';
const ORIGIN = 'https://sgip-web.vercel.app';

test('BFF strips forged headers, signs method+path HMAC, and preserves __Host- cookie', async () => {
  const seen = [];
  const upstream = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      seen.push({
        method: req.method,
        url: req.url,
        headers: req.headers,
        body: Buffer.concat(chunks).toString('utf8'),
      });
      res.statusCode = 201;
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Set-Cookie', '__Host-sgip_session=abc123; Path=/; HttpOnly; Secure; SameSite=Lax');
      res.end(JSON.stringify({ ok: true }));
    });
  });

  await new Promise((resolve) => upstream.listen(0, '127.0.0.1', resolve));
  const { port } = upstream.address();

  const bffHandler = createBffHandler({
    BACKEND_API_URL: `http://127.0.0.1:${port}`,
    SGIP_WEB_CANAL_SECRET: SECRET,
    ALLOWED_WEB_ORIGIN: ORIGIN,
  });

  const proxy = http.createServer(bffHandler);
  await new Promise((resolve) => proxy.listen(0, '127.0.0.1', resolve));
  const proxyPort = proxy.address().port;

  try {
    // 1. Valid origin with forged internal headers -> stripped and re-signed
    const r1 = await fetch(`http://127.0.0.1:${proxyPort}/api/bff?__sgip_path=sesiones`, {
      method: 'POST',
      headers: {
        Origin: ORIGIN,
        'Content-Type': 'application/json',
        'X-SGIP-Canal': 'web',
        'X-SGIP-Canal-Firma': 'forged-signature',
        'X-SGIP-Canal-Ts': '1',
        'X-SGIP-QA-Canal': 'forged-qa',
      },
      body: JSON.stringify({ correo: 'func@example.com' }),
    });
    assert.equal(r1.status, 201);
    assert.match(r1.headers.get('set-cookie') ?? '', /__Host-sgip_session=abc123/);
    assert.equal(seen.length, 1);
    assert.equal(seen[0].url, '/api/v1/sesiones');
    assert.equal(seen[0].headers['x-sgip-qa-canal'], undefined);
    assert.notEqual(seen[0].headers['x-sgip-canal-firma'], 'forged-signature');

    const ts = seen[0].headers['x-sgip-canal-ts'];
    const expectedSig = crypto
      .createHmac('sha256', SECRET)
      .update(`web:${ts}:${ORIGIN}:POST:/api/v1/sesiones`)
      .digest('hex');
    assert.equal(seen[0].headers['x-sgip-canal-firma'], expectedSig);

    // 2. Untrusted origin -> 403 without reaching upstream
    const r2 = await fetch(`http://127.0.0.1:${proxyPort}/api/bff?__sgip_path=sesiones`, {
      method: 'POST',
      headers: { Origin: 'https://attacker.example', 'Content-Type': 'application/json' },
      body: '{}',
    });
    assert.equal(r2.status, 403);
    assert.equal(seen.length, 1);

    // 3. Same-origin GET with sec-fetch-site=same-origin and Cookie -> forwards cookie & signs GET
    const r3 = await fetch(`http://127.0.0.1:${proxyPort}/api/bff?__sgip_path=sesiones/actual`, {
      method: 'GET',
      headers: {
        'Sec-Fetch-Site': 'same-origin',
        Cookie: '__Host-sgip_session=abc123',
      },
    });
    assert.equal(r3.status, 201);
    assert.equal(seen.length, 2);
    assert.equal(seen[1].headers.cookie, '__Host-sgip_session=abc123');
    assert.equal(seen[1].headers.origin, ORIGIN);
  } finally {
    proxy.close();
    upstream.close();
  }
});

test('Same-origin Render BFF streams >5 MiB payloads, binds query string in HMAC, and proxies binary responses', async () => {
  const seen = [];
  const upstream = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      const buf = Buffer.concat(chunks);
      seen.push({ method: req.method, url: req.url, headers: req.headers, bytes: buf.length });
      res.statusCode = 200;
      res.setHeader('Content-Type', 'image/png');
      res.end(Buffer.from([0x89, 0x50, 0x4e, 0x47]));
    });
  });

  await new Promise((resolve) => upstream.listen(0, '127.0.0.1', resolve));
  const { port } = upstream.address();

  const server = createSameOriginServer({
    BACKEND_API_URL: `http://127.0.0.1:${port}`,
    SGIP_WEB_CANAL_SECRET: SECRET,
    ALLOWED_WEB_ORIGIN: ORIGIN,
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const srvPort = server.address().port;

  try {
    // 6 MiB payload (> 4.5 MB Vercel limit) + query string binding
    const bigBuf = Buffer.alloc(6 * 1024 * 1024, 0x41);
    const r = await fetch(`http://127.0.0.1:${srvPort}/api/v1/reportes?estado=recibido`, {
      method: 'POST',
      headers: {
        Origin: ORIGIN,
        'Content-Type': 'application/octet-stream',
        'X-SGIP-Canal': 'web',
      },
      body: bigBuf,
    });
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('content-type'), 'image/png');
    const out = Buffer.from(await r.arrayBuffer());
    assert.deepEqual(out, Buffer.from([0x89, 0x50, 0x4e, 0x47]));
    assert.equal(seen[0].bytes, 6 * 1024 * 1024);

    const ts = seen[0].headers['x-sgip-canal-ts'];
    const expectedSig = crypto
      .createHmac('sha256', SECRET)
      .update(`web:${ts}:${ORIGIN}:POST:/api/v1/reportes?estado=recibido`)
      .digest('hex');
    assert.equal(seen[0].headers['x-sgip-canal-firma'], expectedSig);
  } finally {
    server.close();
    upstream.close();
  }
});

test('Render health probe reaches API without Origin and fails safely when API is down', async () => {
  const upstream = http.createServer((req, res) => {
    assert.equal(req.url, '/api/v1/salud');
    assert.equal(req.headers['x-forwarded-proto'], 'https');
    assert.equal(req.headers.cookie, undefined);
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ ok: true }));
  });
  await new Promise((resolve) => upstream.listen(0, '127.0.0.1', resolve));
  const server = createSameOriginServer({
    BACKEND_API_URL: `http://127.0.0.1:${upstream.address().port}`,
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const url = `http://127.0.0.1:${server.address().port}/api/v1/salud`;
  try {
    const response = await fetch(url);
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true });
    await new Promise((resolve) => upstream.close(resolve));
    const unavailable = await fetch(url);
    assert.equal(unavailable.status, 503);
    assert.equal(unavailable.headers.get('cache-control'), 'no-store');
    assert.deepEqual(await unavailable.json(), {
      detail: 'El servicio no está disponible. Intenta más tarde.',
    });
  } finally {
    server.close();
    upstream.close();
  }
});

test('Static server confines files to dist even when a sibling shares its prefix', async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'sgip-static-'));
  const dist = path.join(root, 'dist');
  const sibling = path.join(root, 'dist-private');
  await fs.mkdir(dist);
  await fs.mkdir(sibling);
  await fs.writeFile(path.join(dist, 'index.html'), 'SPA');
  await fs.writeFile(path.join(sibling, 'secret.txt'), 'private fixture');
  const server = createSameOriginServer({}, dist);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const body = await new Promise((resolve, reject) => {
      http.get({ host: '127.0.0.1', port: server.address().port,
        path: '/../dist-private/secret.txt' }, (response) => {
        const chunks = [];
        response.on('data', (chunk) => chunks.push(chunk));
        response.on('end', () => resolve(Buffer.concat(chunks).toString()));
      }).on('error', reject);
    });
    assert.equal(body, 'SPA');
  } finally {
    await new Promise((resolve) => server.close(resolve));
    await fs.rm(root, { recursive: true });
  }
});

test('Android proxy preserves proof headers, target query and body while stripping web-only trust headers', async () => {
  let seen;
  const upstream = http.createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    seen = { url: req.url, headers: req.headers, body: Buffer.concat(chunks).toString() };
    res.setHeader('Content-Type', 'application/json');
    res.end('{}');
  });
  await new Promise((resolve) => upstream.listen(0, '127.0.0.1', resolve));
  const server = createSameOriginServer({
    BACKEND_API_URL: `http://127.0.0.1:${upstream.address().port}`,
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const target = '/api/v1/reportes?estado=recibido&zona=sector%20uno';
  const proof = {
    'X-SGIP-Canal': 'movil',
    'X-SGIP-Dispositivo-Id': 'dispositivo-qa',
    'X-SGIP-Movil-Ts': '1796234400',
    'X-SGIP-Movil-Nonce': 'nonce-ficticio-de-la-prueba',
    'X-SGIP-Movil-Firma': 'ZmljdGljaWE=',
    Authorization: 'Bearer token-ficticio',
  };
  try {
    const response = await fetch(`http://127.0.0.1:${server.address().port}${target}`, {
      method: 'POST',
      headers: { ...proof, 'Content-Type': 'application/json',
        'X-SGIP-Canal-Firma': 'web-forged', 'X-SGIP-Canal-Ts': '1',
        'X-SGIP-QA-Canal': 'qa-forged' },
      body: '{"descripcion":"Prueba ficticia"}',
    });
    assert.equal(response.status, 200);
    assert.equal(seen.url, target);
    assert.equal(seen.body, '{"descripcion":"Prueba ficticia"}');
    for (const [name, value] of Object.entries(proof)) {
      assert.equal(seen.headers[name.toLowerCase()], value);
    }
    assert.equal(seen.headers['x-sgip-canal-firma'], undefined);
    assert.equal(seen.headers['x-sgip-canal-ts'], undefined);
    assert.equal(seen.headers['x-sgip-qa-canal'], undefined);
  } finally {
    await new Promise((resolve) => server.close(resolve));
    await new Promise((resolve) => upstream.close(resolve));
  }
});
