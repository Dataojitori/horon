// Uses the original Horon README snail and pencil renderer from ./anim.js (or ../snail/anim.js).
'use strict';

(() => {
  const hw = 960;
  const hh = 540;
  const lengthSec = 9.6;
  const hInk = '#332d29';
  const gold = '#a36724';
  const brightGold = '#c97a1a';
  const pGold = '#f4dfaf';
  const pWhite = '#faf5e8';
  const dimStroke = '#c4b7a1';
  const dimFill = '#ede4d3';
  const dimLine = '#d4c8b4';

  const EN = typeof location !== 'undefined' && location.search.includes('lang=en');
  // ?still=1 keeps every hand-drawn line the same shape in every frame (no line boil).
  const STILL = typeof location !== 'undefined' && location.search.includes('still=1');
  const TXT = EN
    ? {
        tag1: '#in',
        tag2: '#out',
        m1: 'Match check',
        m2: 'No dupes',
        m3: 'Client prefs',
        m4: 'Decide price',
        m5: '24h follow-up',
        rec: 'Also read',
        s1: 'Hand to writer',
        s2: 'Set follow-up',
        gate: '· Reviewed first',
        basket: 'Inbox leads',
        bot: 'Writer AI',
        clock: 'Follow-ups',
      }
    : {
        tag1: '#筛单',
        tag2: '#提案',
        m1: '复审配对',
        m2: '查重发',
        m3: '客户偏好',
        m4: '定报价',
        m5: '24h催促',
        rec: '推荐阅读',
        s1: '派给副手写',
        s2: '记跟进闹钟',
        gate: '· 审过才放行',
        basket: '初筛篮',
        bot: '写稿AI',
        clock: '跟进闹钟',
      };

  const hs = (t, a, b) => eio(seg(t, a, b));

  function pulseWindow(t, tIn0, tIn1, tOut0, tOut1) {
    if (t < tIn0 || t >= tOut1) return 0;
    if (t < tIn1) return hs(t, tIn0, tIn1);
    if (t <= tOut0) return 1;
    return 1 - hs(t, tOut0, tOut1);
  }

  function hexRgb(h) {
    return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  }

  function mixHex(c0, c1, k, alpha = 1) {
    const u = clamp(k);
    const a = hexRgb(c0);
    const b = hexRgb(c1);
    const r = Math.round(lerp(a[0], b[0], u));
    const g = Math.round(lerp(a[1], b[1], u));
    const bl = Math.round(lerp(a[2], b[2], u));
    return alpha >= 0.999 ? `rgb(${r},${g},${bl})` : `rgba(${r},${g},${bl},${alpha.toFixed(3)})`;
  }

  function polyPoint(pts, u) {
    const clamped = clamp(u);
    let total = 0;
    const lens = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const L = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
      lens.push(L);
      total += L;
    }
    let target = clamped * total;
    for (let i = 0; i < lens.length; i++) {
      if (target <= lens[i] || i === lens.length - 1) {
        const f = lens[i] > 1e-5 ? target / lens[i] : 0;
        return P2(pts[i], pts[i + 1], clamp(f));
      }
      target -= lens[i];
    }
    return pts[pts.length - 1];
  }

  function hair(pts, color = hInk, w = 2.0, j = 0.36, seed = 7) {
    sk(pts, { w, raw: color, j, d: 0, s: seed });
  }

  function fillShape(pts, fc, edge = hInk, w = 2.0, seed = 8) {
    fl(pts, fc, { j: 0.18, s: seed });
    sk(pts, { w, raw: edge, j: 0.36, d: 0, c: true, s: seed });
  }

  function dotH(x, y, r, f = pWhite, s = hInk, k = 2) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    ctx.fillStyle = f;
    ctx.fill();
    if (s) {
      ctx.strokeStyle = s;
      ctx.lineWidth = k;
      ctx.stroke();
    }
  }

  function hText(text, x, y, px, { ink = hInk, weight = 700, align = 'center', mono = false, alpha = 1, maxW = 0 } = {}) {
    if (alpha <= 0.02) return;
    ctx.save();
    ctx.globalAlpha *= clamp(alpha);
    const family = mono
      ? '"JetBrains Mono", Consolas, monospace'
      : '"Noto Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", sans-serif';
    let size = px;
    ctx.font = `${weight} ${size}px ${family}`;
    if (maxW > 0) {
      const m = ctx.measureText(text).width;
      if (m > maxW) {
        size = Math.max(11, Math.floor((px * maxW) / m));
        ctx.font = `${weight} ${size}px ${family}`;
      }
    }
    ctx.textAlign = align;
    ctx.textBaseline = 'middle';
    ctx.fillStyle = ink;
    ctx.fillText(text, x, y);
    ctx.restore();
  }

  function dashedCurve(pts, dashLen = 7, gapLen = 5, color = dimStroke, w = 1.9) {
    let carry = 0;
    let drawing = true;
    let segLeft = dashLen;
    for (let i = 0; i < pts.length - 1; i++) {
      let a = pts[i];
      const b = pts[i + 1];
      let rem = Math.hypot(b[0] - a[0], b[1] - a[1]);
      while (rem > 1e-4) {
        const step = Math.min(rem, segLeft - carry);
        const next = P2(a, b, step / rem);
        if (drawing) hair([a, next], color, w, 0.18, i + 3);
        a = next;
        rem -= step;
        carry += step;
        if (carry >= segLeft - 1e-4) {
          carry = 0;
          drawing = !drawing;
          segLeft = drawing ? dashLen : gapLen;
        }
      }
    }
  }

  function arrowHead(tip, from, size = 7, color = dimStroke, w = 1.9) {
    const ang = Math.atan2(tip[1] - from[1], tip[0] - from[0]);
    const a1 = ang + Math.PI * 0.82;
    const a2 = ang - Math.PI * 0.82;
    hair(
      [
        [tip[0] + Math.cos(a1) * size, tip[1] + Math.sin(a1) * size],
        tip,
        [tip[0] + Math.cos(a2) * size, tip[1] + Math.sin(a2) * size],
      ],
      color,
      w,
      0.18,
    );
  }

  function paperH() {
    if (!TEX) makeTexture();
    ctx.fillStyle = '#F3ECDD';
    ctx.fillRect(0, 0, hw, hh);
    ctx.save();
    ctx.globalCompositeOperation = 'multiply';
    ctx.globalAlpha = 0.49;
    ctx.drawImage(TEX, 380, 190, 1160, 660, 0, 0, hw, hh);
    ctx.restore();
  }

  // 1. Unified Tag Group (#Tag)
  function drawTagZone(x0, y0, x1, y1, label, lit, seed) {
    const poly = [
      [x0, y0],
      [x1, y0],
      [x1, y1],
      [x0, y1],
    ];
    fl(poly, mixHex('#EFE8D9', '#E9DBC1', lit, lerp(0.22, 0.44, lit)), { j: 0.25, s: seed });
    dashedCurve(poly.concat([poly[0]]), 8, 6, mixHex('#D3C7B3', '#AE8C55', lit), lerp(1.3, 1.7, lit));
    const tabX = x0 + 10;
    const tabY = y0 - 25;
    const tab = [
      [tabX, tabY],
      [tabX + 86, tabY],
      [tabX + 95, y0],
      [tabX, y0],
    ];
    fillShape(tab, mixHex(dimFill, '#EBD096', lit), mixHex(dimStroke, '#8C6930', lit), lerp(1.4, 1.8, lit), seed + 1);
    hText(label, tabX + 45, tabY + 13, 18, { ink: '#473417', weight: 700, alpha: lit, maxW: 78 });
  }

  // 2. Unified Plain Memory Card (all 5 nodes share identical 122x46 shape)
  function drawMemoryCard(cx, cy, title, lit, seed) {
    const w = 122;
    const h = 46;
    const box = [
      [cx - w / 2, cy - h / 2],
      [cx + w / 2, cy - h / 2],
      [cx + w / 2, cy + h / 2],
      [cx - w / 2, cy + h / 2],
    ];
    if (lit > 0.05) fl(box, `rgba(175,136,106,${(0.16 * lit).toFixed(3)})`, { ox: 2, oy: 3, j: 0 });
    fillShape(box, mixHex(dimFill, '#FFFAF0', lit), mixHex(dimStroke, hInk, lit), lerp(1.5, 2.15, lit), seed);

    if (lit < 0.5) {
      ctx.save();
      ctx.globalAlpha *= 1 - lit * 2;
      hair([[cx - 38, cy - 5], [cx + 34, cy - 5]], dimLine, 1.5, 0.15, seed + 2);
      hair([[cx - 38, cy + 6], [cx + 18, cy + 6]], dimLine, 1.5, 0.15, seed + 3);
      ctx.restore();
    }
    if (lit > 0.5) {
      hText(title, cx, cy + 1, 18, { ink: hInk, weight: 700, alpha: lit * 2 - 1, maxW: 108 });
    }
  }

  // 3. Unified Bell Reminder Sensor (all reminders share identical r=21 circle)
  function drawBellSensor(cx, cy, callout, noteCx, noteCy, lit, seed) {
    const r = 21 + 2 * lit;
    const ring = ell(cx, cy, r, r, 0, 0, TAU, 28);
    if (lit > 0.05) fl(ring, `rgba(175,136,106,${(0.18 * lit).toFixed(3)})`, { ox: 2, oy: 3, j: 0 });
    fillShape(ring, mixHex(dimFill, pGold, lit), mixHex(dimStroke, '#8C6528', lit), lerp(1.5, 2.05, lit), seed);

    const dome = [
      [cx - 8, cy + 5],
      [cx - 6, cy - 5],
      [cx, cy - 9.5],
      [cx + 6, cy - 5],
      [cx + 8, cy + 5],
    ];
    fillShape(dome, mixHex('#E5DAC6', '#F2BC4E', lit), mixHex('#B6A891', '#785015', lit), lerp(1.4, 1.75, lit), seed + 1);
    dotH(cx, cy + 7.5, 2.1, mixHex('#B6A891', '#785015', lit), null);

    if (lit > 0.05) {
      ctx.save();
      ctx.globalAlpha *= lit;
      hair([[cx - 13, cy - 8], [cx - 17, cy - 3]], brightGold, 1.8, 0.15, seed + 2);
      hair([[cx + 13, cy - 8], [cx + 17, cy - 3]], brightGold, 1.8, 0.15, seed + 3);

      const bw = 132;
      const bh = 36;
      const note = [
        [noteCx - bw / 2, noteCy - bh / 2],
        [noteCx + bw / 2 - 11, noteCy - bh / 2],
        [noteCx + bw / 2, noteCy - bh / 2 + 11],
        [noteCx + bw / 2, noteCy + bh / 2],
        [noteCx - bw / 2, noteCy + bh / 2],
      ];
      hair([[noteCx - 10, noteCy + bh / 2], [cx + 4, cy - r - 2]], '#A9875A', 1.6, 0.15, seed + 5);
      fl(note, '#af886a28', { ox: 2, oy: 3, j: 0 });
      fillShape(note, pGold, '#987336', 1.8, seed + 4);
      hText(callout, noteCx, noteCy + 1, 17, { ink: hInk, weight: 700, maxW: 118 });
      ctx.restore();
    }
  }

  // 4. Four Unique External Tool Stations
  function drawBasketTool(cx, cy, lit) {
    const edge = mixHex(dimStroke, '#6E5023', lit);
    const inkC = mixHex(dimStroke, hInk, lit);
    const slipFill = mixHex(dimFill, '#FCF7EA', lit);
    fillShape([[cx - 24, cy - 38], [cx - 1, cy - 41], [cx + 2, cy - 10], [cx - 21, cy - 8]], slipFill, edge, lerp(1.4, 1.7, lit), 101);
    fillShape([[cx + 1, cy - 39], [cx + 25, cy - 34], [cx + 21, cy - 7], [cx - 2, cy - 10]], slipFill, edge, lerp(1.4, 1.7, lit), 102);
    fillShape([[cx - 36, cy - 11], [cx + 36, cy - 11], [cx + 27, cy + 23], [cx - 27, cy + 23]], mixHex('#E7DEC9', '#DFC18D', lit), edge, lerp(1.5, 2.0, lit), 105);
    hair([[cx - 32, cy + 1], [cx + 32, cy + 1]], mixHex(dimLine, '#96713B', lit), 1.3, 0.2, 106);
    hair([[cx - 29, cy + 12], [cx + 29, cy + 12]], mixHex(dimLine, '#96713B', lit), 1.3, 0.2, 107);
    hair([[cx - 14, cy - 10], [cx - 11, cy + 22]], mixHex(dimLine, '#96713B', lit), 1.3, 0.2, 108);
    hair([[cx + 14, cy - 10], [cx + 11, cy + 22]], mixHex(dimLine, '#96713B', lit), 1.3, 0.2, 109);
    fillShape([[cx - 40, cy - 17], [cx + 40, cy - 17], [cx + 39, cy - 10], [cx - 39, cy - 10]], mixHex('#EAE1CE', '#E9CF9E', lit), edge, lerp(1.5, 1.9, lit), 111);
    hText(TXT.basket, cx, cy + 43, 17, { ink: inkC, weight: 700, alpha: lit });
  }

  function drawWriterBotTool(cx, cy, lit, t) {
    const edge = mixHex(dimStroke, hInk, lit);
    hair([[cx - 8, cy - 33], [cx - 8, cy - 45]], edge, lerp(1.5, 1.9, lit), 0.2, 120);
    dotH(cx - 8, cy - 48, 3.4, mixHex(dimFill, '#F2BC4E', lit), edge, 1.6);
    fillShape([[cx - 34, cy - 33], [cx + 18, cy - 33], [cx + 18, cy + 11], [cx - 34, cy + 11]], mixHex(dimFill, '#E8E2D5', lit), edge, lerp(1.5, 2.0, lit), 121);
    fillShape([[cx - 27, cy - 26], [cx + 11, cy - 26], [cx + 11, cy + 2], [cx - 27, cy + 2]], mixHex('#F3ECDD', '#FCF9F0', lit), mixHex(dimStroke, '#6D6355', lit), 1.4, 122);
    dotH(cx - 16, cy - 13, 2.5, edge, null);
    dotH(cx, cy - 13, 2.5, edge, null);
    hair([[cx - 12, cy - 5], [cx - 4, cy - 5]], edge, 1.5, 0.2, 123);
    fillShape([[cx + 21, cy - 16], [cx + 53, cy - 12], [cx + 49, cy + 22], [cx + 17, cy + 18]], mixHex(dimFill, '#FFFAF0', lit), edge, lerp(1.4, 1.75, lit), 124);
    const w = lit > 0.2 ? Math.sin(t * 14) * 2.5 : 0;
    fillShape([[cx + 10 + w, cy - 1], [cx + 33 + w, cy - 21], [cx + 38 + w, cy - 16], [cx + 15 + w, cy + 4]], mixHex(dimFill, '#D79B43', lit), edge, lerp(1.4, 1.7, lit), 127);
    hText(TXT.bot, cx + 10, cy + 42, 17, { ink: hInk, weight: 700, alpha: lit });
  }

  function drawClockTool(cx, cy, lit) {
    const edge = mixHex(dimStroke, hInk, lit);
    fillShape([[cx - 44, cy - 16], [cx - 10, cy - 13], [cx - 10, cy + 19], [cx - 44, cy + 16]], mixHex(dimFill, '#FCF6E8', lit), edge, lerp(1.4, 1.8, lit), 131);
    fillShape([[cx - 10, cy - 13], [cx + 22, cy - 16], [cx + 22, cy + 16], [cx - 10, cy + 19]], mixHex(dimFill, '#F5EBDA', lit), edge, lerp(1.4, 1.8, lit), 132);
    const kx = cx + 26;
    const ky = cy + 1;
    hair([[kx - 11, ky + 16], [kx - 15, ky + 22]], edge, 1.8, 0.2, 136);
    hair([[kx + 11, ky + 16], [kx + 15, ky + 22]], edge, 1.8, 0.2, 137);
    fillShape(ell(kx - 12, ky - 16, 6.5, 4.5, -0.5, Math.PI, TAU, 12), mixHex(dimFill, '#EAB857', lit), edge, 1.5, 138);
    fillShape(ell(kx + 12, ky - 16, 6.5, 4.5, 0.5, Math.PI, TAU, 12), mixHex(dimFill, '#EAB857', lit), edge, 1.5, 139);
    fillShape(ell(kx, ky, 18.5, 18.5, 0, 0, TAU, 28), mixHex(dimFill, '#FFFAF0', lit), edge, lerp(1.5, 2.0, lit), 140);
    hair([[kx, ky - 10], [kx, ky], [kx + 8, ky + 3]], edge, 1.8, 0.15, 141);
    hText(TXT.clock, cx + 2, cy + 43, 17, { ink: hInk, weight: 700, alpha: lit });
  }

  function drawEnvelopeAt(x, y, lit) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(0.72, 0.72);
    const edge = mixHex(dimStroke, hInk, lit);
    fillShape([[-52, -60], [52, -60], [51, -2], [-51, -2]], mixHex(dimFill, '#FFF8E7', lit), edge, lerp(1.6, 2.15, lit), 61);
    hair([[-49, -56], [0, -23], [49, -56]], edge, lerp(1.4, 1.75, lit), 0.25, 62);
    ctx.restore();
  }

  function sceneFrame(rawTime) {
    const t = ((rawTime % lengthSec) + lengthSec) % lengthSec;
    T = STILL ? 0 : t; // T drives the snail's idle eye sway and blinking
    BOIL = STILL ? 0 : Math.floor(t * 5);
    N = 0;
    SC = 1;
    cam = { x: 0, y: 0, z: 1 };

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = 'source-over';
    paperH();

    // Spotlight envelopes per beat
    const litBasket = Math.max(pulseWindow(t, 0.0, 0.25, 2.0, 2.45), hs(t, 9.05, 9.55));
    const litTag1 = pulseWindow(t, 0.15, 0.5, 2.15, 2.6);
    const litM1 = pulseWindow(t, 0.2, 0.55, 2.2, 2.65);
    const litRec1 = pulseWindow(t, 0.65, 1.05, 2.15, 2.6);

    const litS1 = pulseWindow(t, 2.65, 3.0, 4.55, 4.95);
    const litBot = pulseWindow(t, 3.0, 3.4, 4.65, 5.05);

    const litGate = pulseWindow(t, 4.85, 5.25, 7.05, 7.45);
    const litM4 = pulseWindow(t, 5.0, 5.4, 6.95, 7.35);
    const checkPulse = pulseWindow(t, 5.35, 5.7, 7.0, 7.35);
    const gateShut = pulseWindow(t, 5.72, 6.02, 7.1, 7.42);

    const litS2 = pulseWindow(t, 7.35, 7.7, 8.95, 9.3);
    const litM5 = pulseWindow(t, 7.55, 7.9, 9.0, 9.35);
    const litClock = pulseWindow(t, 7.75, 8.1, 9.1, 9.45);

    drawTagZone(218, 72, 524, 278, TXT.tag1, litTag1, 1);
    drawTagZone(226, 336, 536, 456, TXT.tag2, Math.max(litM4, litM5), 4);

    const mailY = 394;
    const stopX = 752;
    const goX = 812;

    hair(qb([134, 174], [192, 236], [269, 242], 14), mixHex(dimStroke, '#7D6B53', litBasket), lerp(1.6, 2.3, litBasket), 0.25, 10);
    hair(qb([391, 240], [488, 244], [585, 212], 18), mixHex(dimStroke, '#7D6B53', Math.max(litM1, litS1)), 2.0, 0.25, 11);
    hair(qb([600, 227], [562, 306], [566, mailY], 16), mixHex(dimStroke, '#8A7860', litBot), 1.7, 0.25, 12);
    dashedCurve(cr([[838, mailY], [838, 496], [624, 496], [308, 496], [104, 482]], 10), 8, 6, mixHex(dimStroke, '#8F7B5E', litS2), lerp(1.5, 2.0, litS2));
    dashedCurve(qb([94, 382], [74, 292], [90, 214], 14), 7, 5, mixHex(dimStroke, '#8F7B5E', litClock), lerp(1.5, 1.9, litClock));

    dashedCurve(qb([312, 217], [292, 174], [286, 135], 14), 7, 5, mixHex(dimStroke, brightGold, litRec1), lerp(1.5, 2.3, litRec1));
    arrowHead([286, 136], [289, 154], 7, mixHex(dimStroke, brightGold, litRec1), lerp(1.5, 2.0, litRec1));
    dashedCurve(qb([366, 217], [404, 174], [442, 137], 14), 7, 5, mixHex(dimStroke, brightGold, litRec1), lerp(1.5, 2.3, litRec1));
    arrowHead([442, 138], [425, 154], 7, mixHex(dimStroke, brightGold, litRec1), lerp(1.5, 2.0, litRec1));

    dashedCurve(qb([592, 376], [558, 360], [523, 370], 14), 7, 5, mixHex(dimStroke, brightGold, litM4), lerp(1.5, 2.2, litM4));
    arrowHead([524, 370], [544, 365], 7, mixHex(dimStroke, brightGold, litM4), lerp(1.5, 2.0, litM4));

    dashedCurve(qb([601, 490], [476, 468], [365, 430], 14), 7, 5, mixHex(dimStroke, brightGold, litM5), lerp(1.5, 2.2, litM5));
    arrowHead([366, 430], [388, 438], 7, mixHex(dimStroke, brightGold, litM5), lerp(1.5, 2.0, litM5));

    hair([[627, 206], [760, 206], [760, 142], [816, 142]], mixHex(dimStroke, brightGold, litBot), lerp(1.5, 2.2, litBot), 0.2, 21);
    arrowHead([816, 142], [798, 142], 7, mixHex(dimStroke, brightGold, litBot), lerp(1.5, 2.0, litBot));
    hair([[818, 162], [786, 238], [684, 238], [684, 348]], mixHex(dimStroke, '#9C7340', litBot), lerp(1.4, 1.95, litBot), 0.2, 22);

    hair([[462, 399], [462, 424], [768, 424], [768, mailY + 9]], mixHex(dimStroke, brightGold, Math.max(litM4 * 0.45, checkPulse)), lerp(1.5, 2.35, checkPulse), 0.2, 23);
    hair([[243, 420], [156, 420]], mixHex(dimStroke, brightGold, litClock), lerp(1.5, 2.1, litClock), 0.2, 26);
    arrowHead([157, 420], [175, 420], 7, mixHex(dimStroke, brightGold, litClock), lerp(1.5, 2.0, litClock));

    hair([[566, mailY], [stopX, mailY]], mixHex(dimStroke, '#8F7F67', litGate), lerp(1.6, 2.3, litGate), 0.25, 13);
    hair([[goX, mailY], [918, mailY]], mixHex(dimStroke, brightGold, gateShut), lerp(1.6, 2.3, gateShut), 0.25, 14);

    drawMemoryCard(330, 240, TXT.m1, litM1, 31);
    drawMemoryCard(286, 112, TXT.m2, litRec1, 32);
    drawMemoryCard(448, 114, TXT.m3, litRec1, 33);
    drawMemoryCard(462, 376, TXT.m4, litM4, 34);
    drawMemoryCard(304, 420, TXT.m5, litM5, 35);

    drawBellSensor(606, 206, TXT.s1, 642, 146, litS1, 51);
    drawBellSensor(624, 496, TXT.s2, 666, 448, litS2, 55);

    drawBasketTool(94, 162, litBasket);
    drawWriterBotTool(856, 142, litBot, t);
    drawClockTool(102, 420, litClock);

    if (litGate > 0.04) {
      ctx.save();
      ctx.globalAlpha *= litGate;
      const gx = 776;
      const gy = 302;
      const gShape = [[gx - 78, gy - 22], [gx + 64, gy - 23], [gx + 78, gy - 9], [gx + 78, gy + 22], [gx - 78, gy + 22]];
      fl(gShape, '#af886a28', { ox: 2, oy: 3, j: 0 });
      fillShape(gShape, pGold, '#987336', 1.8, 72);
      hair([[gx, gy + 22], [gx, 352]], '#A9875A', 1.7, 0.2, 74);
      hText(TXT.gate, gx - 2, gy + 1, 17, { ink: hInk, weight: 700, maxW: 140 });
      ctx.restore();
    }

    dotH(stopX, mailY, 6.2, pWhite, mixHex(dimStroke, '#936D3E', litGate), 2.3);
    dotH(goX, mailY, 6.2, pWhite, mixHex(dimStroke, gateShut > 0.8 ? gold : '#8D8171', litGate), 2.2);
    const bladeEnd = [lerp(794, goX, gateShut), lerp(356, mailY, gateShut)];
    hair([[stopX, mailY], bladeEnd], mixHex(dimStroke, gold, litGate), lerp(3.4, 4.8, litGate), 0.25, 75);
    dotH(bladeEnd[0], bladeEnd[1], 3.6, mixHex(dimStroke, gold, litGate), null);

    dotH(918, mailY, 4.0, pWhite, mixHex(dimStroke, '#8F7F67', litGate), 1.7);
    hText('send_email', 922, mailY + 22, 13.5, {
      ink: mixHex('#B8AC97', '#6E6252', litGate),
      weight: 500,
      align: 'right',
      mono: true,
    });

    if (t >= 3.45 && t <= 7.26) {
      let envX = 684;
      let envY = mailY - 1;
      let envLit = Math.max(litBot, litGate);
      if (t < 4.45) {
        const drop = hs(t, 3.45, 4.45);
        const p = polyPoint([[786, 238], [684, 238], [684, mailY - 1]], drop);
        envX = p[0];
        envY = p[1];
      } else if (t > 6.32) {
        const fly = hs(t, 6.32, 7.22);
        envX = lerp(684, 968, fly);
        envLit = 1 - hs(t, 7.02, 7.26);
      }
      drawEnvelopeAt(envX, envY, envLit);
    }

    let snPos = [202, 250];
    let snDir = 1;
    let snMouth = 'flat';
    let eyeAngles = [-1.45, -1.05];
    let pupils = [[0.65, -0.35], [0.7, -0.25]];

    if (t < 2.5) {
      snPos = polyPoint([[152, 202], [182, 238], [202, 252]], hs(t, 0.0, 0.75));
      if (t > 0.7) {
        eyeAngles = [-1.25, -0.88];
        pupils = [[0.62, -0.58], [0.7, -0.48]];
        snMouth = 'open';
      }
    } else if (t < 4.9) {
      snPos = polyPoint([[202, 252], [375, 256], [512, 224]], hs(t, 2.5, 3.25));
      eyeAngles = [-1.3, -0.95];
      pupils = [[0.72, -0.35], [0.78, -0.22]];
      snMouth = t > 3.2 ? 'smile' : 'flat';
    } else if (t < 7.4) {
      snPos = polyPoint([[512, 224], [572, 336], [600, mailY + 2]], hs(t, 4.9, 5.5));
      snMouth = gateShut > 0.6 ? 'smile' : 'flat';
      pupils = t > 5.15 && t < 5.8 ? [[-0.55, 0.35], [-0.45, 0.35]] : [[0.72, -0.25], [0.78, -0.18]];
    } else {
      const snTurn = hs(t, 7.4, 8.05);
      const snReturn = hs(t, 8.45, 9.55);
      if (t <= 8.45) {
        snPos = polyPoint([[600, mailY + 2], [636, 488], [502, 498]], snTurn);
        snDir = -1;
      } else {
        snPos = polyPoint([[502, 498], [184, 476], [110, 338], [152, 202]], snReturn);
        snDir = snReturn < 0.65 ? -1 : 1;
      }
      snMouth = 'smile';
      pupils = [[0.6, -0.3], [0.65, -0.2]];
    }

    drawSnail({
      x: snPos[0],
      y: snPos[1],
      rot: 0,
      dir: snDir,
      sc: 0.86,
      crawl: STILL ? Math.round(t * 1.4 * 6) / 6 : t * 1.4,
      st: 0.5,
      sq: 1,
      mouth: snMouth,
      pu: pupils,
      eA: eyeAngles,
    });
  }

  window.harnessFrame = sceneFrame;
  window.harnessDuration = lengthSec;
  sceneFrame(0);

  if (typeof location === 'undefined' || !location.search.includes('render=1')) {
    const z = performance.now();
    const tick = (now) => {
      sceneFrame(((now - z) / 1000) % window.harnessDuration);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
})();
