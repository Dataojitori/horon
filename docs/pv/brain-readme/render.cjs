// Renders the README WebP with headless Edge. Each frame is drawn natively at the output width
// and piped as PNG straight into libwebp (no mp4 step, no downscaling), so small text stays sharp.
//
// Run from the repo root (needs ffmpeg with libwebp and puppeteer-core in docs/pv/harness/node_modules):
//   node docs/pv/brain-readme/render.cjs            -> brain-graph-snail.webp
//   node docs/pv/brain-readme/render.cjs --en       -> brain-graph-snail.en.webp
// Options: --px 560 (output width), --quality 90, --lossless, --out <dir>
const path = require('node:path');
const fs = require('node:fs');
const url = require('node:url');
const { spawn } = require('node:child_process');

const args = process.argv.slice(2);
const opt = (name, dflt) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : dflt;
};
const en = args.includes('--en');
const px = Number(opt('--px', 560));
const quality = opt('--quality', '90');
const out = path.resolve(opt('--out', __dirname));
const fps = 15;
const puppeteer = require(process.env.PPT || path.resolve(__dirname, '../harness/node_modules/puppeteer-core'));
const edge = process.env.EDGE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const file = path.join(out, `brain-graph-snail${en ? '.en' : ''}.webp`);
  const browser = await puppeteer.launch({ executablePath: edge, headless: 'new' });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGEERR', e.message));
  const query = `?render=1&px=${px}${en ? '&lang=en' : ''}`;
  await page.goto(url.pathToFileURL(path.join(__dirname, 'index.html')).href + query);
  await page.evaluate(() => document.fonts.ready);
  const dur = await page.evaluate(() => window.harnessDuration);
  const frames = Math.round(dur * fps);

  const ff = spawn('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'image2pipe', '-vcodec', 'png', '-framerate', String(fps), '-i', '-',
    '-c:v', 'libwebp_anim', ...(args.includes('--lossless') ? ['-lossless', '1'] : []), '-quality', quality, '-compression_level', '6', '-loop', '0',
    file,
  ], { stdio: ['pipe', 'ignore', 'inherit'] });
  const done = new Promise((r, j) => {
    ff.on('error', j);
    ff.on('close', (c) => (c === 0 ? r() : j(Error('ffmpeg ' + c))));
  });

  for (let i = 0; i < frames; i++) {
    const data = await page.evaluate((t) => {
      window.harnessFrame(t);
      return document.getElementById('c').toDataURL('image/png');
    }, i / fps);
    if (!ff.stdin.write(Buffer.from(data.split(',')[1], 'base64'))) {
      await new Promise((r) => ff.stdin.once('drain', r));
    }
  }
  ff.stdin.end();
  await done;
  await browser.close();
  console.log(file, `${frames} frames`, `${fs.statSync(file).size} bytes`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
