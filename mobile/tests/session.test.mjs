import assert from 'node:assert/strict';
import { test } from 'node:test';

import { createSessionClient } from '../src/services/session.ts';

globalThis.__DEV__ = true;
process.env.EXPO_PUBLIC_API_URL = 'https://api.example.test';
const credentials = { correo: 'ficticio@example.test', contrasena: ' clave-ficticia ' };
const publicSession = {
  usuario: { id: 'id-ficticio', nombre: 'Ciudadana Ficticia', correo: credentials.correo, rol: 'ciudadano' },
  expira_en: new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString(),
  inactiva_en: new Date(Date.now() + 30 * 60 * 1000).toISOString(),
};
const opaqueToken = 'token-ficticio';
const base = 'https://api.example.test/api/v1/sesiones';

test('Expo Web delega la credencial a la cookie en los tres métodos', async (t) => {
  const methods = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    methods.push(options.method);
    assert.equal(url, options.method === 'POST' ? base : `${base}/actual`);
    assert.equal(options.credentials, 'include');
    assert.equal(options.headers['X-SGIP-Canal'], 'web');
    assert.equal(options.headers.Authorization, undefined);
    if (options.method === 'POST') assert.deepEqual(JSON.parse(options.body), credentials);
    const status = { POST: 201, GET: 200, DELETE: 204 }[options.method];
    return { status, json: async () => publicSession };
  });
  const client = createSessionClient({ canal: 'web' });
  assert.deepEqual(await client.signIn(credentials), publicSession);
  assert.deepEqual(await client.restore(), publicSession);
  await client.signOut();
  assert.deepEqual(methods, ['POST', 'GET', 'DELETE']);
});

test('Expo nativo restaura y revoca el token presentado mediante almacenamiento seguro', async (t) => {
  let saved = null;
  const store = {
    read: async () => saved,
    save: async (token) => { saved = token; },
    clear: async () => { saved = null; },
  };
  let requests = 0;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    requests++;
    assert.equal(options.credentials, 'omit');
    assert.equal(options.headers['X-SGIP-Canal'], 'movil');
    if (options.method === 'POST') {
      assert.equal(url, base);
      assert.equal(options.headers.Authorization, undefined);
      return { status: 201, json: async () => ({ ...publicSession, token: opaqueToken }) };
    }
    assert.equal(url, `${base}/actual`);
    assert.equal(options.headers.Authorization, `Bearer ${opaqueToken}`);
    return { status: options.method === 'DELETE' ? 204 : 200, json: async () => publicSession };
  });
  const client = createSessionClient({ canal: 'movil', store });
  assert.equal(await client.restore(), null);
  assert.equal(requests, 0);
  assert.deepEqual(await client.signIn(credentials), publicSession);
  assert.equal(saved, opaqueToken);
  assert.deepEqual(await client.restore(), publicSession);
  await client.signOut();
  assert.equal(saved, null);
  assert.equal(requests, 3);
});

test('una respuesta 401 invalida el token almacenado al comprobar la sesión', async (t) => {
  let cleared = false;
  const store = {
    read: async () => opaqueToken,
    save: async () => assert.fail('No debe reemplazar el token'),
    clear: async () => { cleared = true; },
  };
  t.mock.method(globalThis, 'fetch', async () => ({ status: 401 }));
  assert.equal(await createSessionClient({ canal: 'movil', store }).restore(), null);
  assert.ok(cleared);
});

test('revoca la sesión recién emitida si falla el almacenamiento seguro', async (t) => {
  const store = {
    read: async () => null,
    save: async () => { throw new Error('detalle interno'); },
    clear: async () => assert.fail('El error no debe eliminar una credencial anterior'),
  };
  const methods = [];
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    methods.push(options.method);
    if (options.method === 'POST') {
      return { status: 201, json: async () => ({ ...publicSession, token: opaqueToken }) };
    }
    assert.equal(options.headers.Authorization, `Bearer ${opaqueToken}`);
    return { status: 204 };
  });
  await assert.rejects(createSessionClient({ canal: 'movil', store }).signIn(credentials), /almacenamiento seguro/);
  assert.deepEqual(methods, ['POST', 'DELETE']);
});

test('los errores de autenticación muestran mensajes controlados', async (t) => {
  let status = 401;
  t.mock.method(globalThis, 'fetch', async () => ({ status }));
  const client = createSessionClient({ canal: 'web' });
  for (const [code, expected] of [[401, /no son correctos/], [403, /no tiene acceso/], [422, /Revisa el correo/], [503, /no está disponible/]]) {
    status = code;
    await assert.rejects(client.signIn(credentials), expected);
  }
});

test('un fallo de red al cerrar sesión conserva el token para reintentar', async (t) => {
  const store = {
    read: async () => opaqueToken,
    save: async () => assert.fail('No debe guardar token'),
    clear: async () => assert.fail('El servidor no confirmó la revocación'),
  };
  t.mock.method(globalThis, 'fetch', async () => { throw new TypeError('conexión interrumpida'); });
  await assert.rejects(createSessionClient({ canal: 'movil', store }).signOut(), /Comprueba tu conexión/);
});

test('la aplicación no habilita sesiones vencidas ni tokens en respuestas web', async (t) => {
  let value = { ...publicSession, expira_en: '2000-01-01T00:00:00Z' };
  t.mock.method(globalThis, 'fetch', async () => ({ status: 201, json: async () => value }));
  const client = createSessionClient({ canal: 'web' });
  await assert.rejects(client.signIn(credentials), /no se pudo verificar/);
  value = { ...publicSession, token: opaqueToken };
  await assert.rejects(client.signIn(credentials), /no se pudo verificar/);
});
