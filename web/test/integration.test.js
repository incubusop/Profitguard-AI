import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const serverPath = path.resolve(here, '../server/index.js');
const root = path.resolve(here, '../..');
const port = 3317;
const server = spawn(process.execPath, [serverPath], { cwd: root, env: { ...process.env, PORT: String(port) }, stdio: 'ignore', windowsHide: true });

async function waitForServer() {
  for (let i = 0; i < 60; i++) {
    try { const response = await fetch(`http://127.0.0.1:${port}/api/health`); if (response.ok) return; } catch {}
    await delay(250);
  }
  throw new Error('API server did not start');
}

test('Node API + Python analysis worker accept upload and return unified summaries', async t => {
  t.after(() => { server.kill(); });
  await waitForServer();
  const health = await fetch(`http://127.0.0.1:${port}/api/health`).then(r => r.json());
  assert.equal(health.status, 'ok');
  const page = await fetch(`http://127.0.0.1:${port}/`).then(r => r.text());
  assert.match(page, /<div id="root"><\/div>/);
  assert.match(page, /assets\/index-/);

  const lines = ['InvoiceNo,StockCode,Description,Quantity,UnitPrice,InvoiceDate,CustomerID,Country'];
  for (let i = 0; i < 56; i++) {
    const day = new Date(Date.UTC(2024, 0, 1 + i)).toISOString().slice(0, 10);
    lines.push(`INV-${i + 1},SKU-${i % 4},Sample product ${i % 4},${1 + (i % 5)},${10 + (i % 3)},${day} 10:00:00,C${i % 7},GB`);
  }
  lines.push('CANCEL-1,SKU-1,Sample product 1,-2,12,2024-02-26 10:00:00,C1,GB');
  const form = new FormData();
  form.append('file', new Blob([lines.join('\n')], { type: 'text/csv' }), 'fixture.csv');
  const response = await fetch(`http://127.0.0.1:${port}/api/analyze`, { method: 'POST', body: form });
  const result = await response.json();
  assert.equal(response.status, 200, JSON.stringify(result));
  assert.equal(result.origin, 'Uploaded: fixture.csv');
  assert.equal(result.metrics.valid_rows, 57);
  assert.ok(result.metrics.gross_sales_proxy > 0);
  assert.ok(result.metrics.return_value_proxy > 0);
  assert.ok(result.daily.length > 0);
  assert.ok(result.products.length > 0);
  assert.ok(Array.isArray(result.forecast));
  assert.ok(result.anomalies.every(row => !Object.hasOwn(row, 'customer_id')));
  assert.ok(result.products.every(row => !Object.hasOwn(row, 'customer_id')));

  const demoResponse = await fetch(`http://127.0.0.1:${port}/api/demo`);
  const demo = await demoResponse.json();
  assert.equal(demoResponse.status, 200);
  assert.equal(demo.origin, 'UCI Online Retail II');
  assert.equal(demo.metrics.valid_rows, 1067371);
  assert.equal(demo.products.length, 50);
  assert.equal(demo.daily.length, 604);
});



