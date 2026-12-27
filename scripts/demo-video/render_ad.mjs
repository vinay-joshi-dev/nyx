import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('apps/web/node_modules/playwright'));

const rootDir = process.cwd();
const adHtmlPath = path.join(rootDir, 'scripts', 'demo-video', 'ad.html');
const outPngPath = path.join(rootDir, 'nyx-product-ad.png');

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  viewport: { width: 1600, height: 1000 },
  deviceScaleFactor: 2, // Renders razor-sharp 3200x2000 Retina print/ad graphic
});

await page.goto(`file://${adHtmlPath.replace(/\\/g, '/')}`, { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: outPngPath, type: 'png' });
await browser.close();

console.log(`Advertisement graphic saved: ${outPngPath}`);
