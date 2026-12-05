// Turns the canvas animation into one animated SVG that stays sharp at any screen scaling.
// Every canvas draw call is recorded as a vector element in the local coordinates it was drawn in.
// An element drawn the same way in many frames is stored once; a CSS animation switches its
// opacity and position (transform) frame by frame, so a moving snail is one set of shapes that moves.
//
// Run from the repo root (needs Edge and puppeteer-core in docs/pv/harness/node_modules):
//   node docs/pv/brain-readme/to_svg.cjs          -> brain-graph-snail.svg
//   node docs/pv/brain-readme/to_svg.cjs --en     -> brain-graph-snail.en.svg
// Options: --fps 15, --width 560 (display width written into the SVG), --out <dir>,
//          --max-hold 0.33 (longest a still picture may stay, in seconds; longer stills are cut short),
//          --frame <n> (export one still frame), --dump (write dump.json with per-element frame counts)
const path = require('node:path');
const fs = require('node:fs');
const url = require('node:url');

const args = process.argv.slice(2);
const opt = (name, dflt) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : dflt;
};
const en = args.includes('--en');
const fps = Number(opt('--fps', 15));
const width = Number(opt('--width', 560));
const out = path.resolve(opt('--out', __dirname));
const single = opt('--frame', null);
const puppeteer = require(process.env.PPT || path.resolve(__dirname, '../harness/node_modules/puppeteer-core'));
const edge = process.env.EDGE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

// Runs inside the page: wraps CanvasRenderingContext2D so draws on #c are also recorded.
// Each recorded op is [key, alpha, matrix]: key is the SVG element in local coordinates (plus its clips).
function installRecorder() {
  const C = document.getElementById('c');
  const P = CanvasRenderingContext2D.prototype;
  const rec = { ops: null, segs: [], clips: [[]], clipDefs: new Map(), bg: null, warn: new Set() };

  const n1 = (v) => {
    const r = Math.round(v * 10) / 10;
    return Object.is(r, -0) ? 0 : r;
  };
  const tp = (m, x, y) => [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f];
  const inv = (m) => {
    const det = m.a * m.d - m.b * m.c;
    return {
      a: m.d / det, b: -m.b / det, c: -m.c / det, d: m.a / det,
      e: (m.c * m.f - m.d * m.e) / det, f: (m.b * m.e - m.a * m.f) / det,
    };
  };
  // Absolute segments -> path string in the local space of `mi` (inverse of the draw-time matrix).
  const dstr = (segs, mi) => {
    let s = '';
    let prev = '';
    for (const g of segs) {
      if (g[0] === 'Z') { s += 'Z'; prev = 'Z'; continue; }
      const pts = [];
      for (let i = 1; i < g.length; i += 2) {
        const [x, y] = tp(mi, g[i], g[i + 1]);
        pts.push(n1(x) + ' ' + n1(y));
      }
      const cmd = g[0];
      if (cmd === 'L' && (prev === 'L' || prev === 'M')) s += ' ' + pts.join(' ');
      else s += cmd + pts.join(' ');
      prev = cmd;
    }
    return s;
  };
  const color = (s, kind) => {
    if (typeof s !== 'string') {
      rec.warn.add('non-color ' + kind);
      return ['#000', 1];
    }
    if (s[0] === '#') return [s, 1];
    const m = s.match(/rgba?\(([^)]+)\)/);
    if (!m) return [s, 1];
    const p = m[1].split(',').map((v) => v.trim());
    return [`rgb(${p[0]},${p[1]},${p[2]})`, p[3] === undefined ? 1 : Number(p[3])];
  };
  const matStr = (m) => [m.a, m.b, m.c, m.d].map((v) => {
    const r = Math.round(v * 1000) / 1000;
    return Object.is(r, -0) ? 0 : r;
  }).concat([n1(m.e), n1(m.f)]).join(',');
  const emit = (ctx, paint, build) => {
    const a = ctx.globalAlpha;
    if (a < 0.004) return;
    const m = ctx.getTransform();
    const mi = inv(m);
    const clips = rec.clips[rec.clips.length - 1].map((segs) => {
      const d = dstr(segs, mi);
      let id = rec.clipDefs.get(d);
      if (!id) {
        id = 'k' + rec.clipDefs.size.toString(36);
        rec.clipDefs.set(d, id);
      }
      return id;
    });
    rec.ops.push([clips.join(',') + '|' + build(mi, m), Math.round(a * 100) / 100, matStr(m), paint.join('|')]);
  };
  const add = (seg) => rec.segs.push(seg);
  const abs = (ctx, ...xy) => {
    const m = ctx.getTransform();
    const outp = [];
    for (let i = 0; i < xy.length; i += 2) outp.push(...tp(m, xy[i], xy[i + 1]));
    return outp;
  };

  const orig = {};
  for (const k of ['beginPath', 'moveTo', 'lineTo', 'closePath', 'arc', 'rect', 'quadraticCurveTo', 'bezierCurveTo',
    'stroke', 'fill', 'fillRect', 'fillText', 'clip', 'save', 'restore', 'drawImage', 'ellipse', 'strokeRect', 'strokeText']) {
    orig[k] = P[k];
  }
  const mine = (ctx) => ctx.canvas === C;
  const on = (ctx) => mine(ctx) && rec.ops;
  const hasPath = () => rec.segs.length > 0;

  P.save = function (...a) {
    if (mine(this)) rec.clips.push(rec.clips[rec.clips.length - 1].slice());
    return orig.save.apply(this, a);
  };
  P.restore = function (...a) {
    if (mine(this) && rec.clips.length > 1) rec.clips.pop();
    return orig.restore.apply(this, a);
  };
  P.beginPath = function (...a) {
    if (on(this)) rec.segs = [];
    return orig.beginPath.apply(this, a);
  };
  P.moveTo = function (x, y) {
    if (on(this)) add(['M', ...abs(this, x, y)]);
    return orig.moveTo.call(this, x, y);
  };
  P.lineTo = function (x, y) {
    if (on(this)) add([hasPath() ? 'L' : 'M', ...abs(this, x, y)]);
    return orig.lineTo.call(this, x, y);
  };
  P.closePath = function () {
    if (on(this) && hasPath()) add(['Z']);
    return orig.closePath.call(this);
  };
  P.arc = function (x, y, r, s, e, ccw) {
    if (on(this)) {
      const TAU = Math.PI * 2;
      let sweep = e - s;
      if (Math.abs(sweep) >= TAU) sweep = ccw ? -TAU : TAU;
      else if (!ccw && sweep < 0) sweep += TAU;
      else if (ccw && sweep > 0) sweep -= TAU;
      const m = this.getTransform();
      const scale = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c));
      const n = Math.max(8, Math.ceil((Math.abs(sweep) * r * scale) / 3));
      for (let i = 0; i <= n; i++) {
        const t = s + (sweep * i) / n;
        add([hasPath() ? 'L' : 'M', ...abs(this, x + r * Math.cos(t), y + r * Math.sin(t))]);
      }
    }
    return orig.arc.call(this, x, y, r, s, e, ccw);
  };
  P.rect = function (x, y, w, h) {
    if (on(this)) {
      add(['M', ...abs(this, x, y)]);
      add(['L', ...abs(this, x + w, y)]);
      add(['L', ...abs(this, x + w, y + h)]);
      add(['L', ...abs(this, x, y + h)]);
      add(['Z']);
    }
    return orig.rect.call(this, x, y, w, h);
  };
  P.quadraticCurveTo = function (cx, cy, x, y) {
    if (on(this)) add(['Q', ...abs(this, cx, cy, x, y)]);
    return orig.quadraticCurveTo.call(this, cx, cy, x, y);
  };
  P.bezierCurveTo = function (a, b, c, d, x, y) {
    if (on(this)) add(['C', ...abs(this, a, b, c, d, x, y)]);
    return orig.bezierCurveTo.call(this, a, b, c, d, x, y);
  };
  for (const k of ['ellipse', 'strokeRect', 'strokeText']) {
    P[k] = function (...a) {
      if (on(this)) rec.warn.add('unsupported ' + k);
      return orig[k].apply(this, a);
    };
  }
  P.stroke = function (...a) {
    if (on(this) && hasPath()) {
      const segs = rec.segs.slice();
      const [c, o] = color(this.strokeStyle, 'stroke');
      const w = Math.round(this.lineWidth * 100) / 100;
      const cap = this.lineCap;
      const join = this.lineJoin;
      emit(this, ['stroke', c, o, w], (mi) => `<path d="${dstr(segs, mi)}" fill="none" stroke-linecap="${cap}" stroke-linejoin="${join}"/>`);
    }
    return orig.stroke.apply(this, a);
  };
  P.fill = function (...a) {
    if (on(this) && hasPath()) {
      const segs = rec.segs.slice();
      const [c, o] = color(this.fillStyle, 'fill');
      emit(this, ['fill', c, o], (mi) => `<path d="${dstr(segs, mi)}"/>`);
    }
    return orig.fill.apply(this, a);
  };
  P.fillRect = function (x, y, w, h) {
    if (on(this)) {
      const [c, o] = color(this.fillStyle, 'fill');
      emit(this, ['fill', c, o], () => `<rect x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${n1(h)}"/>`);
    }
    return orig.fillRect.call(this, x, y, w, h);
  };
  P.clip = function (...a) {
    if (on(this) && hasPath()) rec.clips[rec.clips.length - 1].push(rec.segs.slice());
    return orig.clip.apply(this, a);
  };
  P.fillText = function (text, x, y, ...a) {
    if (on(this)) {
      const [c, o] = color(this.fillStyle, 'text');
      const f = this.font.match(/^(?:(\w+)\s+)?(?:(\d+)\s+)?([\d.]+)px\s+(.+)$/);
      const weight = f && f[2] ? f[2] : f && /^\d+$/.test(f[1] || '') ? f[1] : (this.font.includes('bold') ? '700' : '400');
      const size = f ? Number(f[3]) : 16;
      const mono = /mono|consolas/i.test(this.font);
      const anchor = { center: 'middle', left: 'start', start: 'start', right: 'end', end: 'end' }[this.textAlign] || 'start';
      const base = { middle: 'central', top: 'text-before-edge', bottom: 'text-after-edge', alphabetic: 'auto' }[this.textBaseline] || 'auto';
      const esc = String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      emit(this, ['fill', c, o], () => `<text x="${n1(x)}" y="${n1(y)}" class="${mono ? 'm' : 's'}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" dominant-baseline="${base}">${esc}</text>`);
    }
    return orig.fillText.call(this, text, x, y, ...a);
  };
  P.drawImage = function (...a) {
    const r = orig.drawImage.apply(this, a);
    if (on(this)) {
      // The only image on the main canvas is the paper, drawn first: keep it as one background bitmap.
      if (!rec.bg) rec.bg = C.toDataURL('image/jpeg', 0.82);
      rec.ops.length = 0;
    }
    return r;
  };

  window.__frame = (t) => {
    rec.ops = [];
    rec.segs = [];
    rec.clips = [[]];
    window.harnessFrame(t);
    const ops = rec.ops;
    rec.ops = null;
    return ops;
  };
  window.__defs = () => ({
    bg: rec.bg,
    clips: [...rec.clipDefs].map(([d, id]) => [id, d]),
    warn: [...rec.warn],
  });
}

// Longest common subsequence of keys (Hunt–Szymanski), returning matched [i in s, j in g] pairs.
function lcsPairs(s, g) {
  const pos = new Map();
  g.forEach((e, j) => {
    let l = pos.get(e.key);
    if (!l) pos.set(e.key, (l = []));
    l.push(j);
  });
  const tails = [];
  const nodes = [];
  for (let i = 0; i < s.length; i++) {
    const l = pos.get(s[i][0]);
    if (!l) continue;
    for (let t = l.length - 1; t >= 0; t--) {
      const j = l[t];
      let lo = 0;
      let hi = tails.length;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (tails[mid] < j) lo = mid + 1;
        else hi = mid;
      }
      tails[lo] = j;
      nodes[lo] = { i, j, prev: lo > 0 ? nodes[lo - 1] : null };
    }
  }
  const pairs = [];
  for (let n = nodes[tails.length - 1]; n; n = n.prev) pairs.push([n.i, n.j]);
  return pairs.reverse();
}

(async () => {
  const browser = await puppeteer.launch({ executablePath: edge, headless: 'new' });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('PAGEERR', e.message));
  await page.goto(url.pathToFileURL(path.join(__dirname, 'index.html')).href + `?render=1&still=1${en ? '&lang=en' : ''}`);
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(installRecorder);
  const dur = await page.evaluate(() => window.harnessDuration);
  const frames = single !== null ? 1 : Math.round(dur * fps);

  // Merge each frame's draw list into one global order that every frame's order is a subsequence of.
  let g = [];
  for (let f = 0; f < frames; f++) {
    const t = single !== null ? Number(single) / fps : f / fps;
    const s = await page.evaluate((t) => window.__frame(t), t);
    const pairs = lcsPairs(s, g);
    const next = [];
    let gi = 0;
    let pi = 0;
    for (let i = 0; i < s.length; i++) {
      let e;
      if (pi < pairs.length && pairs[pi][0] === i) {
        const j = pairs[pi][1];
        while (gi < j) next.push(g[gi++]);
        e = g[gi++];
        pi++;
      } else {
        e = { key: s[i][0], alpha: new Float32Array(frames), mat: new Array(frames).fill(''), paint: new Array(frames).fill('') };
      }
      e.alpha[f] = s[i][1];
      e.mat[f] = s[i][2];
      e.paint[f] = s[i][3];
      next.push(e);
    }
    while (gi < g.length) next.push(g[gi++]);
    g = next;
  }
  // changed[f]: does something happen between frame f-1 and f? The snail's in-place crawl ripple
  // (its body poses switching while it stands still) does not count; the snail moving does.
  const isSnail = (e) => e.mat.some((m) => /^-?0\.86,/.test(m));
  const snailAt = (f) => g.find((e) => isSnail(e) && e.alpha[f] > 0)?.mat[f] || '';
  const changed = new Array(frames).fill(true);
  for (let f = 1; f < frames; f++) {
    changed[f] = snailAt(f) !== snailAt(f - 1) || g.some((e) => !isSnail(e) && (e.alpha[f] !== e.alpha[f - 1]
      || (e.alpha[f] > 0 && (e.mat[f] !== e.mat[f - 1] || e.paint[f] !== e.paint[f - 1]))));
  }
  if (args.includes('--holds')) {
    const runs = [];
    for (let f = 1; f < frames; f++) {
      if (!changed[f]) {
        const start = f - 1;
        while (f < frames && !changed[f]) f++;
        runs.push(`${(start / fps).toFixed(2)}s-${(f / fps).toFixed(2)}s (${f - start} frames)`);
      }
    }
    console.log('still stretches:', runs.join(', '));
  }
  // Shorten long still stretches: keep at most --max-hold seconds of each, drop the rest of its frames.
  const maxHold = Math.max(1, Math.round(Number(opt('--max-hold', 0.33)) * fps));
  const keep = new Array(frames).fill(true);
  for (let f = 1, run = 0; f < frames; f++) {
    run = changed[f] ? 0 : run + 1;
    if (run >= maxHold) keep[f] = false;
  }
  const kept = keep.map((k, f) => (k ? f : -1)).filter((f) => f >= 0);
  const total = kept.length / fps;
  const pct = new Map(kept.map((f, i) => [f, +((i / kept.length) * 100).toFixed(3)]));
  const defs = await page.evaluate(() => window.__defs());
  await browser.close();
  if (defs.warn.length) console.warn('warnings:', defs.warn.join('; '));
  if (args.includes('--dump')) {
    fs.writeFileSync(path.join(out, 'dump.json'), JSON.stringify(g.map((e) => [Array.from(e.alpha).filter((v) => v > 0).length, e.key, Array.from(e.alpha).findIndex((v) => v > 0), e.mat.find((m) => m)])));
  }

  // Group elements by their timeline of opacity, transform and colour; each distinct timeline is one CSS class.
  // Whatever stays constant goes on the group as a plain attribute instead of into the animation.
  const IDENT = '1,0,0,1,0,0';
  const paintCss = (p) => {
    const [kind, c, o, w] = p.split('|');
    return `${kind}:${c};${kind}-opacity:${o}${w ? `;stroke-width:${w}px` : ''}`;
  };
  const paintAttr = (p) => {
    const [kind, c, o, w] = p.split('|');
    return ` ${kind}="${c}"${Number(o) < 1 ? ` ${kind}-opacity="${o}"` : ''}${w ? ` stroke-width="${w}"` : ''}`;
  };
  const classes = new Map();
  const css = [];
  for (const e of g) {
    // Frames where the element is hidden keep the nearest visible transform and colour, so nothing jumps while invisible.
    const fill = (arr) => {
      let last = arr.find((v) => v) || '';
      return arr.map((v) => (v ? (last = v) : last));
    };
    const mats = fill(e.mat);
    const paints = fill(e.paint);
    const alphas = Array.from(e.alpha, (v) => Math.round(v * 100) / 100);
    const animA = frames > 1 && new Set(alphas).size > 1;
    const animM = frames > 1 && new Set(mats).size > 1;
    const animP = frames > 1 && new Set(paints).size > 1;
    let attrs = '';
    if (!animA && alphas[0] !== 1) attrs += ` opacity="${alphas[0]}"`;
    if (!animM && mats[0] !== IDENT) attrs += ` transform="matrix(${mats[0]})"`;
    if (!animP) attrs += paintAttr(paints[0]);
    e.attrs = attrs;
    e.cls = '';
    if (!animA && !animM && !animP) continue;
    const step = (f) => [animA ? `opacity:${alphas[f]}` : '', animM ? `transform:matrix(${mats[f]})` : '', animP ? paintCss(paints[f]) : '']
      .filter(Boolean).join(';');
    const steps = [];
    for (let f = 0; f < frames; f++) steps.push(step(f));
    const sig = kept.map((f) => steps[f]).join('/');
    let c = classes.get(sig);
    if (!c) {
      c = 'a' + classes.size.toString(36);
      classes.set(sig, c);
      const kf = [];
      let prev = null;
      for (const f of kept) {
        if (steps[f] !== prev) kf.push(`${pct.get(f)}%{${steps[f]}}`);
        prev = steps[f];
      }
      kf.push(`100%{${prev}}`);
      css.push(`.${c}{animation:${c} ${+total.toFixed(3)}s step-end infinite}@keyframes ${c}{${kf.join('')}}`);
    }
    e.cls = c;
  }

  const body = [];
  let open = null;
  let depth = 0;
  for (const e of g) {
    const bar = e.key.indexOf('|');
    const clip = e.key.slice(0, bar);
    const el = e.key.slice(bar + 1);
    const group = `${e.cls}|${e.attrs}|${clip}`;
    if (group !== open) {
      if (open !== null) body.push('</g>'.repeat(depth));
      const clips = clip ? clip.split(',') : [];
      body.push(`<g${e.cls ? ` class="${e.cls}"` : ''}${e.attrs}>` + clips.map((id) => `<g clip-path="url(#${id})">`).join(''));
      depth = 1 + clips.length;
      open = group;
    }
    body.push(el);
  }
  if (open !== null) body.push('</g>'.repeat(depth));

  const h = Math.round((width * 540) / 960);
  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${h}" viewBox="0 0 960 540">`,
    `<style>.s{font-family:"Noto Sans SC","Noto Sans CJK SC","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}.m{font-family:"JetBrains Mono",Consolas,Menlo,monospace}${css.join('')}</style>`,
    `<defs>${defs.clips.map(([id, d]) => `<clipPath id="${id}"><path d="${d}"/></clipPath>`).join('')}</defs>`,
    defs.bg ? `<image href="${defs.bg}" width="960" height="540"/>` : '',
    ...body,
    '</svg>',
  ].join('\n');
  fs.mkdirSync(out, { recursive: true });
  const file = path.join(out, `brain-graph-snail${single !== null ? '-frame' + single : ''}${en ? '.en' : ''}.svg`);
  fs.writeFileSync(file, svg);
  console.log(file, `${frames} frames`, `${g.length} elements`, `${classes.size} timelines`, `loop ${total.toFixed(2)}s`, `${svg.length} bytes`, `bg ${defs.bg ? defs.bg.length : 0} bytes`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
