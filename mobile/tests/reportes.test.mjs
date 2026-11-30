import assert from 'node:assert/strict';
import test from 'node:test';

process.env.EXPO_PUBLIC_API_URL = 'https://api.sgip.example';

import {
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
