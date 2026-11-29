import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

const [runtime, apiPort = '8000', webPort = '5173', expoPort = '8081'] = process.argv.slice(2);
if (!runtime || !path.isAbsolute(runtime)) {
  throw new Error('Indica la ruta absoluta de RuntimeRoot y, opcionalmente, los puertos API, web y Expo.');
}
for (const port of [apiPort, webPort, expoPort]) {
  if (!/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535) {
    throw new Error('Los puertos deben ser números entre 1 y 65535.');
  }
}

const require = createRequire(path.join(runtime, 'qa-navegador', 'package.json'));
const { chromium } = require('playwright-core');
const endpoint = `http://127.0.0.1:${apiPort}/api/v1/ciudadanos`;
const password = `reg-qa-${randomUUID()}`;
const run = randomUUID();
const results = [];
const browser = await chromium.launch({ channel: 'msedge', headless: true });

try {
  for (const [client, origin, width] of [
    ['web', `http://127.0.0.1:${webPort}`, 1280],
    ['expo-web', `http://localhost:${expoPort}`, 390],
  ]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const email = `sgip-${client}-${run}@example.com`;
    const name = 'Persona Ficticia QA';

    try {
      await page.goto(origin, { waitUntil: 'domcontentloaded', timeout: 90_000 });
      const inputs = page.locator('input:visible');
      await inputs.nth(3).waitFor({ timeout: 75_000 });
      assert.equal(await inputs.count(), 4);
      for (const [index, value] of [name, email, password, password].entries()) {
        await inputs.nth(index).fill(value);
      }

      const [response] = await Promise.all([
        page.waitForResponse(
          item => item.url() === endpoint && item.request().method() === 'POST',
          { timeout: 20_000 },
        ),
        page.getByRole('button', { name: 'Crear mi cuenta', exact: true }).click(),
      ]);
      assert.equal(response.status(), 201);
      assert.equal(response.headers()['access-control-allow-origin'], origin);
      await page.getByRole('button', { name: 'Registrar otra cuenta', exact: true }).waitFor({ timeout: 15_000 });

      const duplicate = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nombre: name, correo: email.toUpperCase(), contrasena: password }),
        signal: AbortSignal.timeout(10_000),
      });
      assert.equal(duplicate.status, 409);
      results.push({ client, email, created: response.status(), duplicate: duplicate.status });
      console.log(`${client}: registro 201, CORS y confirmación en pantalla, duplicado 409.`);
    } finally {
      await page.close();
    }
  }

  const invalid = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ nombre: 'Persona Ficticia QA', correo: 'invalido', contrasena: password }),
    signal: AbortSignal.timeout(10_000),
  });
  assert.equal(invalid.status, 422);
  assert(!(await invalid.text()).includes(password));
  console.log('API: validación 422 con respuesta saneada.');
  await writeFile(path.join(runtime, 'registro-resultados.json'), JSON.stringify(results, null, 2) + '\n');
} finally {
  await browser.close();
}
