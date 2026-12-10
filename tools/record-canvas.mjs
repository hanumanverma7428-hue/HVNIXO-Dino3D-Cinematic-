/*
 * Headless capture of html/desert-view.html for GitHub Actions.
 * Seeks the canvas timeline deterministically (no 10-minute real-time wait)
 * and writes a PNG sequence for FFmpeg to encode.
 */
import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import process from 'node:process';

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const root = path.resolve(new URL('..', import.meta.url).pathname);
const html = path.join(root, 'html', 'desert-view.html');
const out = path.resolve(arg('out', 'output/canvas-frames'));
const frames = Number(arg('frames', '240'));
const span = Number(arg('span', '600')); // 10-minute timeline compressed into N frames

fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto(pathToFileURL(html).href, { waitUntil: 'load' });
  await page.waitForFunction(() => !!window.__desertCapture, null, { timeout: 10000 });
  await page.evaluate(() => window.__desertCapture.pause());

  for (let i = 0; i < frames; i++) {
    const t = (i / Math.max(1, frames - 1)) * span;
    await page.evaluate((v) => window.__desertCapture.setElapsed(v), t);
    // Two animation frames: one to draw with the new elapsed value, one to settle.
    await page.evaluate(() => new Promise((r) =>
      requestAnimationFrame(() => requestAnimationFrame(r))));
    const dataUrl = await page.evaluate(() =>
      document.getElementById('desertCanvas').toDataURL('image/png'));
    const file = path.join(out, `frame_${String(i + 1).padStart(4, '0')}.png`);
    fs.writeFileSync(file, Buffer.from(dataUrl.split(',')[1], 'base64'));
    if ((i + 1) % 40 === 0) console.log(`captured ${i + 1}/${frames}`);
  }
  console.log('CAPTURE_COMPLETE', out, frames);
} finally {
  await browser.close();
}
