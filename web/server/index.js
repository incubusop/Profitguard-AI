import express from 'express';
import multer from 'multer';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const app = express();
const upload = multer({ dest: path.join(os.tmpdir(), 'profitguard-upload-'), limits: { fileSize: 100 * 1024 * 1024 } });
const execFileAsync = promisify(execFile);
const port = Number(process.env.PORT || 3001);
const host = process.env.HOST || '127.0.0.1';
const python = process.env.PYTHON || 'python';
let demoPromise;
const demoCache = path.join(root, 'work', 'data', 'demo_analysis.json');

function processFile(filePath, origin) {
  return execFileAsync(python, [path.join(root, 'work', 'api', 'analyze.py'), filePath, origin], {
    cwd: root,
    maxBuffer: 16 * 1024 * 1024,
    timeout: 10 * 60 * 1000,
    windowsHide: true,
  }).then(({ stdout }) => JSON.parse(stdout));
}

app.get('/api/health', (_req, res) => res.json({ status: 'ok', service: 'ProfitGuard AI API' }));
app.get('/api/demo', async (_req, res, next) => {
  try {
    if (fs.existsSync(demoCache)) {
      const cached = fs.readFileSync(demoCache, 'utf8').replace(/^\uFEFF/, '');
      return res.type('application/json').send(cached);
    }
    const file = path.join(root, 'work', 'data', 'raw', 'online_retail_II.xlsx');
    if (!fs.existsSync(file)) return res.status(404).json({ error: 'UCI workbook is not available. Use the upload endpoint or download it using the documented script.' });
    if (!demoPromise) demoPromise = processFile(file, 'UCI Online Retail II').catch(error => { demoPromise = undefined; throw error; });
    res.json(await demoPromise);
  } catch (error) { next(error); }
});
app.post('/api/analyze', upload.single('file'), async (req, res, next) => {
  if (!req.file) return res.status(400).json({ error: 'Select a CSV or Excel file.' });
  const ext = path.extname(req.file.originalname).toLowerCase();
  if (!['.csv', '.xlsx', '.xls'].includes(ext)) {
    fs.rm(req.file.path, { force: true }, () => {});
    return res.status(400).json({ error: 'Supported formats are CSV, XLSX, and XLS.' });
  }
  try { res.json(await processFile(req.file.path, `Uploaded: ${req.file.originalname}`)); }
  catch (error) { next(error); }
  finally { fs.rm(req.file.path, { force: true }, () => {}); }
});
app.use((error, _req, res, _next) => {
  const status = error instanceof multer.MulterError ? 413 : 500;
  res.status(status).json({ error: status === 413 ? 'Upload is larger than the 100 MB limit.' : (error.message || 'Analysis failed.') });
});

const dist = path.join(root, 'web', 'dist');
if (fs.existsSync(dist)) {
  app.use(express.static(dist));
  app.get('*path', (_req, res) => res.sendFile(path.join(dist, 'index.html')));
}

const server = app.listen(port, host);
server.once('listening', () => {
  console.log(`ProfitGuard API ready at http://${host}:${port}`);
});
server.on('error', error => {
  console.error(`ProfitGuard API failed to listen on ${host}:${port}: ${error.message}`);
  process.exitCode = 1;
});
