import assert from 'node:assert/strict';
import test from 'node:test';

process.env.EXPO_PUBLIC_API_URL = 'https://api.sgip.example';

import {
  authHeaders,
  createMobileReport,
  evidenceImageUrl,
  listMyMobileReports,
  MobileReportError,
} from '../src/services/reportes.ts';

test('mobile reports client sends Bearer token on movil and cookie on web', async () => {
  const seen = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    seen.push({ url, init });
    return new Response(JSON.stringify({ items: [] }), { status: 200 });
  };
  try {
    await listMyMobileReports({ canal: 'movil', token: 'tok-123' });
    await listMyMobileReports({ canal: 'web' });
    assert.equal(seen[0].init.credentials, 'omit');
    assert.equal(seen[0].init.headers.Authorization, 'Bearer tok-123');
    assert.equal(seen[0].init.headers['X-SGIP-Canal'], 'movil');
    assert.equal(seen[1].init.credentials, 'include');
    assert.equal(seen[1].init.headers['X-SGIP-Canal'], 'web');
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('mobile reports client maps 403 and network errors cleanly', async () => {
  const originalFetch = globalThis.fetch;
  const auth = { canal: 'movil', token: 'tok-123' };
  globalThis.fetch = async () => new Response('{}', { status: 403 });
  try {
    await assert.rejects(() => listMyMobileReports(auth), (err) => err instanceof MobileReportError && err.status === 403);
    globalThis.fetch = async () => {
      throw new Error('offline');
    };
    await assert.rejects(() => listMyMobileReports(auth), (err) => err instanceof MobileReportError && err.status === 0);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('mobile reports client uploads FormData Blob, builds evidence URL, and maps 422 detail', async () => {
  const originalFetch = globalThis.fetch;
  const auth = { canal: 'movil', token: 'tok-ios-58' };
  let seenInit;
  globalThis.fetch = async (_url, init) => {
    seenInit = init;
    return new Response(JSON.stringify({ id: 'rep-1', codigo: 'REP-2026-000004' }), { status: 201 });
  };
  try {
    const fd = new FormData();
    fd.append('ubicacion_texto', 'Calle QA 123');
    fd.append('foto', new Blob([new Uint8Array([0xff, 0xd8, 0xff])], { type: 'image/jpeg' }), 'evidencia.jpg');
    const created = await createMobileReport(auth, fd);
    assert.equal(created.codigo, 'REP-2026-000004');
    assert.equal(seenInit.method, 'POST');
    assert.ok(seenInit.body instanceof FormData);
    assert.equal(seenInit.headers['Content-Type'], undefined);
    assert.equal(evidenceImageUrl('rep-1', 'ev-1'), 'https://api.sgip.example/api/v1/reportes/rep-1/evidencias/ev-1');
    assert.equal(authHeaders(auth).Authorization, 'Bearer tok-ios-58');

    globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Formato de fotografía no admitido.' }), { status: 422 });
    await assert.rejects(
      () => createMobileReport(auth, fd),
      (err) => err instanceof MobileReportError && err.status === 422 && err.message === 'Formato de fotografía no admitido.',
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});
