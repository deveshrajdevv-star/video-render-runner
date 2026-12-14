import fs from 'node:fs'; import path from 'node:path'; import { spawn } from 'node:child_process';
import puppeteer from 'puppeteer';

const args = Object.fromEntries(process.argv.slice(2).map((a) => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const ROOT = path.resolve('.');

const chromeCandidates = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].filter(Boolean);
const chromePath = chromeCandidates.find((p) => fs.existsSync(p));
const browser = await puppeteer.launch({
  headless: true,
  executablePath: chromePath || undefined,
  args: [
    '--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage',
    '--allow-file-access-from-files', '--disable-web-security',
    '--hide-scrollbars', '--force-color-profile=srgb',
    '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
    '--ignore-gpu-blocklist', '--run-all-compositor-stages-before-draw'
  ]
});
const page = await browser.newPage();
await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
page.on('console', (m) => { if (['error', 'warning', 'warn'].includes(m.type())) console.log('[page]', m.type(), m.text()); });
page.on('pageerror', (e) => console.log('[pageerror]', e.message));

const query = `render=1${args.style ? `&style=${args.style}` : ''}`;
await page.goto(`file://${ROOT}/index.html?${query}`, { waitUntil: 'load', timeout: 60000 });
await page.waitForFunction('window.__ready === true', { timeout: 120000 });

const gpu = await page.evaluate(() => {
  const gl = document.createElement('canvas').getContext('webgl2');
  const x = gl && gl.getExtension('WEBGL_debug_renderer_info');
  return x ? gl.getParameter(x.UNMASKED_RENDERER_WEBGL) : 'unknown';
});
console.log('GPU:', gpu);

const total = await page.evaluate('window.total');
const N = +(args.n || 8);
const grab = async (t) => Buffer.from(
  await page.evaluate((tt, n) => {
    window.renderAt(tt, n);
    return document.getElementById('stage').toDataURL('image/png').split(',')[1];
  }, t, N),
  'base64'
);

const fps = +(args.fps || 30), from = +(args.from || 0), to = +(args.to || total), n = Math.round((to - from) * fps);
const outFile = args.out || 'out/chunk.mp4'; fs.mkdirSync(path.dirname(outFile) || '.', { recursive: true });
const ff = spawn('ffmpeg', [
  '-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
  '-c:v', 'libx264', '-preset', 'medium', '-crf', String(args.crf || 16), '-pix_fmt', 'yuv420p', '-profile:v', 'high',
  '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', outFile
], { stdio: ['pipe', 'inherit', 'inherit'] });

const t0 = Date.now();
for (let i = 0; i < n; i++) {
  const buf = await grab(from + i / fps);
  if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
  if (i % 10 === 0 || i === n - 1) {
    const s = (Date.now() - t0) / 1000;
    console.log(`frame ${i + 1}/${n} (${s.toFixed(1)}s)`);
  }
}
ff.stdin.end(); await new Promise((r) => ff.on('close', r));
console.log('DONE ->', outFile, `${n} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`);

await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 5000))]);
try { browser.process()?.kill('SIGKILL'); } catch {}
process.exit(0);
