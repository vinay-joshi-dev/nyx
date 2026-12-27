import { spawn } from 'node:child_process';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('apps/web/node_modules/playwright'));

const FPS = 30;
const DURATION_SECONDS = 32;
const TOTAL_FRAMES = FPS * DURATION_SECONDS; // 960 crisp 1080p frames

const rootDir = process.cwd();
const studioPath = path.join(rootDir, 'scripts', 'demo-video', 'studio.html');
const soundtrackPath = path.join(rootDir, 'scripts', 'demo-video', 'soundtrack.wav');
const outputVideoPath = path.join(rootDir, 'nyx-product-demo.mp4');

// Resolve bundled ffmpeg binary from Python imageio_ffmpeg
const ffmpegPath = await new Promise((resolve, reject) => {
  const py = spawn(
    'python',
    ['-c', 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())'],
    { cwd: rootDir }
  );
  let out = '';
  py.stdout.on('data', (d) => (out += d.toString()));
  py.on('close', (code) => {
    if (code === 0 && out.trim()) resolve(out.trim());
    else reject(new Error('Could not locate ffmpeg binary via imageio_ffmpeg'));
  });
});

console.log(`Using FFmpeg: ${ffmpegPath}`);
console.log(`Rendering ${TOTAL_FRAMES} frames at 1920x1080 (${FPS}fps)...`);

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  viewport: { width: 1920, height: 1080 },
  deviceScaleFactor: 1,
});

await page.goto(`file://${studioPath.replace(/\\/g, '/')}`, { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);

const ffmpeg = spawn(
  ffmpegPath,
  [
    '-y',
    '-f',
    'image2pipe',
    '-vcodec',
    'png',
    '-r',
    String(FPS),
    '-i',
    '-',
    '-i',
    soundtrackPath,
    '-c:v',
    'libx264',
    '-preset',
    'medium',
    '-crf',
    '16',
    '-pix_fmt',
    'yuv420p',
    '-c:a',
    'aac',
    '-b:a',
    '192k',
    '-shortest',
    '-movflags',
    '+faststart',
    outputVideoPath,
  ],
  { stdio: ['pipe', 'inherit', 'inherit'] }
);

const ffmpegDone = new Promise((resolve, reject) => {
  ffmpeg.on('close', (code) => {
    if (code === 0) resolve();
    else reject(new Error(`FFmpeg exited with code ${code}`));
  });
  ffmpeg.on('error', reject);
});

for (let frame = 0; frame < TOTAL_FRAMES; frame++) {
  const t = frame / FPS;
  await page.evaluate((timeSec) => window.__renderAt(timeSec), t);
  const pngBuffer = await page.screenshot({ type: 'png' });
  const canContinue = ffmpeg.stdin.write(pngBuffer);
  if (!canContinue) {
    await new Promise((res) => ffmpeg.stdin.once('drain', res));
  }
  if (frame % 120 === 0) {
    console.log(`Progress: ${frame}/${TOTAL_FRAMES} frames (${((frame / TOTAL_FRAMES) * 100).toFixed(0)}%)`);
  }
}

ffmpeg.stdin.end();
await ffmpegDone;
await browser.close();

console.log(`Demo video created successfully: ${outputVideoPath}`);
