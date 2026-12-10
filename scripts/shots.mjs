// Render screenshots of the local site into .preview/ for visual checks.
// Self-contained: starts its own static server and a headless Chrome,
// captures each shot, and cleans both up on exit. Run via `make shots`.
// Mobile widths go through CDP device-metrics emulation because headless
// Chrome's --window-size has a ~500px floor.
import { spawn } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outDir = path.join(root, '.preview');
const port = Number(process.env.SHOTS_PORT ?? 8799);
const debugPort = Number(process.env.SHOTS_DEBUG_PORT ?? 9222);
const chromeBin =
  process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const base = `http://localhost:${port}`;

const SHOTS = [
  { name: 'index-desktop', path: '/', width: 1280, height: 1600, mobile: false },
  { name: 'index-mobile', path: '/', width: 375, height: 812, mobile: true },
];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitFor(check, what, tries = 50) {
  for (let i = 0; i < tries; i++) {
    try {
      if (await check()) return;
    } catch {}
    await sleep(200);
  }
  throw new Error(`timed out waiting for ${what}`);
}

// Watchdog so a wedged browser can never hang the terminal.
const watchdog = setTimeout(() => {
  console.error('shots: timed out');
  process.exit(1);
}, 120_000);

rmSync(outDir, { recursive: true, force: true });
mkdirSync(outDir, { recursive: true });

const server = spawn(
  'python3',
  ['-m', 'http.server', String(port), '--directory', path.join(root, 'site')],
  { stdio: 'ignore' },
);
const chrome = spawn(
  chromeBin,
  [
    '--headless',
    '--disable-gpu',
    '--hide-scrollbars',
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=${path.join(outDir, 'chrome-profile')}`,
    'about:blank',
  ],
  { stdio: 'ignore' },
);

const cleanup = () => {
  chrome.kill();
  server.kill();
  clearTimeout(watchdog);
};
process.on('exit', cleanup);

try {
  if (typeof WebSocket !== 'function') throw new Error('this script needs Node with a built-in WebSocket (>= 21)');
  await waitFor(() => fetch(`${base}/`).then((r) => r.ok), 'the static server');
  const targets = async () => {
    const response = await fetch(`http://127.0.0.1:${debugPort}/json`);
    return (await response.json()).filter((t) => t.type === 'page');
  };
  await waitFor(async () => (await targets()).length > 0, 'chrome devtools');

  const ws = new WebSocket((await targets())[0].webSocketDebuggerUrl);
  let nextId = 0;
  const pending = new Map();
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message.result);
      pending.delete(message.id);
    }
  };
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const id = ++nextId;
      pending.set(id, resolve);
      ws.send(JSON.stringify({ id, method, params }));
    });

  await send('Page.enable');
  for (const shot of SHOTS) {
    await send('Emulation.setDeviceMetricsOverride', {
      width: shot.width,
      height: shot.height,
      deviceScaleFactor: shot.mobile ? 2 : 1,
      mobile: shot.mobile,
    });
    await send('Page.navigate', { url: base + shot.path });
    await sleep(2500); // let webfonts and images settle
    const { data } = await send('Page.captureScreenshot', {
      format: 'png',
      captureBeyondViewport: true,
    });
    writeFileSync(path.join(outDir, `${shot.name}.png`), Buffer.from(data, 'base64'));
    console.log(`shots: wrote .preview/${shot.name}.png`);
  }
  ws.close();
} catch (error) {
  console.error(`shots: ${error.message}`);
  process.exitCode = 1;
} finally {
  cleanup();
}
