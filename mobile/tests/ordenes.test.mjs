import assert from 'node:assert/strict';
import test from 'node:test';

import { generateIdempotencyKey, uploadSquadActivityEvidence } from '../src/services/ordenes.ts';

test('generateIdempotencyKey returns distinct valid UUID v4 values', () => {
  const k1 = generateIdempotencyKey();
  const k2 = generateIdempotencyKey();
  const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
  assert.match(k1, uuidRe);
  assert.match(k2, uuidRe);
  assert.notEqual(k1, k2);
});

test('uploadSquadActivityEvidence preserves the same Idempotency-Key across retries', async () => {
  process.env.EXPO_PUBLIC_API_URL = 'https://api.example.test';
  const originalFetch = globalThis.fetch;
  const seenKeys = [];

  globalThis.fetch = async (_input, init) => {
    const headers = init?.headers ?? {};
    seenKeys.push(headers['Idempotency-Key']);
    if (seenKeys.length === 1) {
      throw new TypeError('network lost after server persisted');
    }
    return new Response(JSON.stringify({
      id: 'ev-1',
      actividad_id: 'act-1',
      momento: 'durante',
      nombre_archivo: 'foto.jpg',
      mime_type: 'image/jpeg',
      tamano_bytes: 123,
      creado_en: '2026-12-02T19:00:00Z',
    }), { status: 201, headers: { 'Content-Type': 'application/json' } });
  };

  try {
    const key = generateIdempotencyKey();
    const form = new FormData();
    form.append('momento', 'durante');

    await assert.rejects(
      () => uploadSquadActivityEvidence({ canal: 'movil', token: 'tok-1' }, 'ord-1', 'act-1', form, key),
      /No pudimos conectar con el servidor/,
    );
    const res = await uploadSquadActivityEvidence({ canal: 'movil', token: 'tok-1' }, 'ord-1', 'act-1', form, key);
    assert.equal(res.id, 'ev-1');
    assert.deepEqual(seenKeys, [key, key]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
