import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const folder = path.join(root, "don't push", 'release', 'DECEMBER_2026');
const browser = await chromium.launch({
  executablePath: process.env.CHIATECH_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
});
try {
  for (const id of ['e063', 'e064']) {
    const source = path.join(folder, id);
    const page = await browser.newPage();
    await page.goto(pathToFileURL(path.join(source, 'index.html')).href);
    await page.evaluate(() => document.fonts.ready);
    const broken = await page.locator('img').evaluateAll(images => images.filter(image => !image.naturalWidth).map(image => image.src));
    if (broken.length) throw new Error(`Missing images in ${id}: ${broken.join(', ')}`);
    const pdf = path.join(source, `${id}-editorial-proof.pdf`);
    await page.pdf({ path: pdf, printBackground: true, preferCSSPageSize: true, tagged: true, outline: true });
    const stat = await fs.stat(pdf);
    console.log(`${id} HTML and PDF proof: ${stat.size} bytes`);
    await page.close();
  }
} finally {
  await browser.close();
}
