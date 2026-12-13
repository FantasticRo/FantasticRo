#!/usr/bin/env node
/**
 * Zero-Day Strike: board renderer
 *
 * Writes the board as an SVG that is safe to embed in a GitHub README:
 *   - no <script> and no external requests (fonts are embedded as data: URIs)
 *   - CSS-only motion: a radar sweep that pings the last probe, and a terminal cursor.
 *     Both switch off for viewers who ask their OS for reduced motion.
 *
 * Input is the board as a visitor can see it, not the hidden solution:
 *
 *   {
 *     "board": 1,
 *     "grid": ["???????", "PP?????", "23?????", ".1?????", ".1?????", ".1X????", ".1?????"],
 *         one string per row (A, B, C...), one character per column (1, 2, 3...)
 *         ?  unscanned       .  scanned, no adjacent zero-days       1-8  adjacent zero-days
 *         X  live zero-day   P  patched (a cell of a fully hit chain)
 *     "lastProbe": "F3",     null before the first probe
 *     "probes": 3,           probes fired by players (the boot scan is not a probe)
 *     "chains": [{ "id": "KERN-RCE", "size": 4, "hits": 1, "module": "SHELL" }, ...],
 *     "log": [{ "n": 3, "op": "@visitor42", "coord": "F3", "type": "hit", "text": "KERN-RCE 1/4" }, ...]
 *         type: online | boot | hit | patch | miss | secured. The last 4 entries are shown.
 *   }
 *
 * CLI   node render.mjs state.json > board.svg
 *       node render.mjs state.json --static > board.svg     no animation
 *       node render.mjs state.json --alt                    alt text for the README image
 * API   import { renderBoard, altText } from './render.mjs'
 */
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { FONTS, ADVANCE, METRICS } from './fonts.mjs';

const W = 860;
const H = 512;
const M = 28; // content margin
const TOP = 106; // main area top
const BOTTOM = 486; // main area bottom
const RIGHT_X = 392; // right column left edge
const CUT = 16; // frame chamfer

// One meaning per colour, everywhere on the board.
const C = {
  bg: '#050A10',
  text: '#CFE8F1',
  soft: '#8FB0BF',
  dim: '#5F8597',
  mute: '#2C4B5D',
  bright: '#EEFCFF',
  cyan: '#19E6FF', // interface
  amber: '#FFB547', // proximity warning (adjacent counts)
  red: '#FF3D5A', // live zero-day
  green: '#3DFFA2', // patched / installed
  magenta: '#FF4FD8', // players and their last move
};
// Adjacent counts warm up as they rise but never reach the live zero-day red.
const HEAT = [null, '#F6CB7E', '#FFB547', '#FF9B3D', '#FF8536', '#FF7633', '#FF6B33', '#FF6233', '#FF5A33'];

const LOG_TYPES = {
  online: ['online', C.cyan],
  boot: ['boot', C.cyan],
  hit: ['zero-day', C.red],
  patch: ['patched', C.green],
  miss: ['clean', C.dim],
  secured: ['secured', C.green],
};

const ROW_NAMES = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const MONO_ADV = METRICS.monoAdvance;
const SWEEP_S = 4.2; // seconds per radar cycle
const SWEEP_ACTIVE = 70; // % of the cycle spent sweeping; the rest is a pause

const r2 = (v) => Math.round(v * 100) / 100;
const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const pad = (v, w = 2) => String(v).padStart(w, '0');
const clip = (s, max) => (s.length > max ? s.slice(0, max - 1) + '~' : s);
const isPlayer = (op) => String(op ?? '').startsWith('@');

function hash(str) {
  let h = 0x811c9dc5;
  for (let i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 0x01000193);
  return (h >>> 0).toString(36).slice(0, 6);
}

function measure(str, size, weight = 700, ls = 0) {
  const table = ADVANCE[weight];
  let w = 0;
  for (const ch of String(str)) {
    const code = ch.charCodeAt(0);
    w += (code >= 32 && code < 127 ? table[code - 32] : 0.6) * size + ls;
  }
  return w;
}
const monoW = (str, size) => String(str).length * MONO_ADV * size;

function T(x, y, content, o = {}) {
  const a = [
    `x="${r2(x)}"`,
    `y="${r2(y)}"`,
    `class="${o.fam === 'd' ? 'd' : 'm'}"`,
    `font-size="${o.s ?? 11}"`,
    `fill="${o.f ?? C.text}"`,
  ];
  if (o.w) a.push(`font-weight="${o.w}"`);
  if (o.a) a.push(`text-anchor="${o.a}"`);
  if (o.ls) a.push(`letter-spacing="${o.ls}"`);
  if (o.op != null) a.push(`opacity="${o.op}"`);
  return `<text ${a.join(' ')}>${content}</text>`;
}
const monoMid = (cy, size = 11) => cy + (METRICS.monoCap * size) / 2;
const dispMid = (cy, size) => cy + (METRICS.displayCap * size) / 2;

function parseCoord(coord) {
  const m = /^([A-Z])(\d{1,2})$/i.exec(String(coord ?? '').trim());
  return m ? { r: ROW_NAMES.indexOf(m[1].toUpperCase()), c: Number(m[2]) - 1 } : null;
}

function derive(state) {
  let fog = 0;
  for (const row of state.grid) for (const ch of row) if (ch === '?') fog++;
  const vulns = state.chains.reduce((s, c) => s + c.size, 0);
  const hits = state.chains.reduce((s, c) => s + Math.min(c.hits, c.size), 0);
  const patched = state.chains.filter((c) => c.hits >= c.size);
  const secured = patched.length === state.chains.length;
  const acc = state.probes > 0 ? Math.round((hits / state.probes) * 100) : null;
  const lastOp = [...state.log].reverse().find((e) => isPlayer(e.op)) ?? null;
  return { fog, vulns, hits, patched, secured, acc, lastOp };
}

function geometry(state) {
  const rows = state.grid.length;
  const cols = state.grid[0].length;
  const gap = 4;
  const cell = Math.floor((282 - gap * (cols - 1)) / cols);
  const gw = cols * cell + (cols - 1) * gap;
  const gh = rows * cell + (rows - 1) * gap;
  const S = { x: M, y: TOP, w: RIGHT_X - M - 32, h: BOTTOM - TOP };
  const gx = S.x + Math.round((S.w - gw) / 2) + 8;
  const gy = S.y + 32;
  const band = 48; // sweep band height
  const travel = gh + 6 + band + 4;
  return { rows, cols, gap, cell, gw, gh, S, gx, gy, band, travel, at: (r, c) => ({ x: gx + c * (cell + gap), y: gy + r * (cell + gap) }) };
}

const framePath = () => `M${CUT + 1} 1H${W - 1}V${H - CUT - 1}L${W - CUT - 1} ${H - 1}H1V${CUT + 1}Z`;

function brackets(x, y, s, o = 3, L = 8) {
  const a = x - o, b = y - o, c = x + s + o, d = y + s + o;
  return `M${a} ${b + L}V${b}H${a + L}M${c - L} ${b}H${c}V${b + L}M${c} ${d - L}V${d}H${c - L}M${a + L} ${d}H${a}V${d - L}`;
}

/* ---------- defs ---------- */

function styles(g, anim, uid, pingAt) {
  let s =
    `@font-face{font-family:'zds-display';font-weight:600;src:url(data:font/woff2;base64,${FONTS.display600}) format('woff2')}` +
    `@font-face{font-family:'zds-display';font-weight:700;src:url(data:font/woff2;base64,${FONTS.display700}) format('woff2')}` +
    `@font-face{font-family:'zds-mono';font-weight:400;src:url(data:font/woff2;base64,${FONTS.mono}) format('woff2')}` +
    `.d{font-family:'zds-display','Chakra Petch','Segoe UI',system-ui,sans-serif}` +
    `.m{font-family:'zds-mono','Departure Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}`;
  if (!anim) return s;
  s +=
    `.${uid}-sweep{animation:${uid}-sweep ${SWEEP_S}s linear infinite}` +
    `.${uid}-cursor{animation:${uid}-blink 1.1s step-end infinite}` +
    `@keyframes ${uid}-sweep{0%{transform:translateY(0)}${SWEEP_ACTIVE}%,100%{transform:translateY(${g.travel}px)}}` +
    `@keyframes ${uid}-blink{50%{opacity:0}}`;
  if (pingAt != null) {
    const a = r2(pingAt);
    s +=
      `.${uid}-ping{opacity:0;transform-box:fill-box;transform-origin:center;animation:${uid}-ping ${SWEEP_S}s linear infinite}` +
      `@keyframes ${uid}-ping{0%,${a}%{opacity:0;transform:scale(1)}${r2(a + 0.4)}%{opacity:1;transform:scale(1)}${r2(a + 14)}%,100%{opacity:0;transform:scale(1.9)}}`;
  }
  s += `@media (prefers-reduced-motion:reduce){.${uid}-sweep,.${uid}-ping{display:none}.${uid}-cursor{animation:none}}`;
  return s;
}

function defs(g, anim, uid, pingAt) {
  return `<defs>
<style>${styles(g, anim, uid, pingAt)}</style>
<pattern id="zds-dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".8" fill="${C.cyan}" fill-opacity=".07"/></pattern>
<pattern id="zds-scan" width="4" height="3" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000" fill-opacity=".2"/></pattern>
<radialGradient id="zds-scope" cx=".5" cy=".45" r=".62"><stop offset="0" stop-color="${C.cyan}" stop-opacity=".075"/><stop offset="1" stop-color="${C.cyan}" stop-opacity="0"/></radialGradient>
<radialGradient id="zds-vignette" cx=".5" cy=".5" r=".75"><stop offset=".6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".38"/></radialGradient>
<radialGradient id="zds-hit" cx=".5" cy=".5" r=".55"><stop offset="0" stop-color="${C.red}" stop-opacity=".42"/><stop offset="1" stop-color="${C.red}" stop-opacity="0"/></radialGradient>
<linearGradient id="zds-sweep" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${C.cyan}" stop-opacity="0"/><stop offset="1" stop-color="${C.cyan}" stop-opacity=".16"/></linearGradient>
<linearGradient id="zds-rule" gradientUnits="userSpaceOnUse" x1="${M}" y1="0" x2="${W - M}" y2="0"><stop offset="0" stop-color="${C.cyan}" stop-opacity=".55"/><stop offset=".6" stop-color="${C.cyan}" stop-opacity=".14"/><stop offset="1" stop-color="${C.cyan}" stop-opacity=".05"/></linearGradient>
<filter id="zds-glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="zds-frame"><path d="${framePath()}"/></clipPath>
<clipPath id="zds-grid"><rect x="${g.gx - 3}" y="${g.gy - 3}" width="${g.gw + 6}" height="${g.gh + 6}"/></clipPath>
<symbol id="zds-bug" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M9.6 6.9 7.9 4.9M14.4 6.9l1.7-2"/><path d="M8.7 9.7a3.3 3.3 0 0 1 6.6 0"/><rect x="7.4" y="9.7" width="9.2" height="10.3" rx="4.6"/><path d="M12 12.6v7.3M7.4 12.9H4.7M7.4 16.1H4.3M8 19l-2.3 1.7M16.6 12.9h2.7M16.6 16.1h3.1M16 19l2.3 1.7"/></g></symbol>
<symbol id="zds-shield" viewBox="0 0 24 24"><path d="M12 2.8 19.2 5.6v5.7c0 4.5-3 8.1-7.2 9.9-4.2-1.8-7.2-5.4-7.2-9.9V5.6z" fill="currentColor" fill-opacity=".16" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="m8.6 12.2 2.4 2.4 4.5-4.7" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></symbol>
<symbol id="zds-lock" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"><rect x="5" y="10.6" width="14" height="9.6" rx="1.4"/><path d="M8.3 10.6V8.1a3.7 3.7 0 0 1 7.4 0v2.5"/></g></symbol>
</defs>`;
}

/* ---------- header ---------- */

function header(state, d) {
  const o = [];
  const tx = M, ty = 52, ts = 26, tls = 2;
  const title = 'ZERO-DAY STRIKE';
  // A slight red/blue split: the only decorative type treatment on the board.
  o.push(T(tx - 1.2, ty, title, { fam: 'd', s: ts, w: 700, ls: tls, f: C.magenta, op: 0.5 }));
  o.push(T(tx + 1.2, ty, title, { fam: 'd', s: ts, w: 700, ls: tls, f: C.cyan, op: 0.5 }));
  o.push(T(tx, ty, title, { fam: 'd', s: ts, w: 700, ls: tls, f: C.bright }));
  let x = tx + measure(title, ts, 700, tls) + 10;
  o.push(T(x, ty, `#${pad(state.board, 3)}`, { s: 13, f: C.dim }));
  x += monoW(`#${pad(state.board, 3)}`, 13) + 16;
  const stCol = d.secured ? C.green : C.red;
  o.push(`<circle cx="${r2(x + 4)}" cy="${ty - 5}" r="3.5" fill="${stCol}" filter="url(#zds-glow)"/>`);
  o.push(T(x + 13, ty, d.secured ? 'secured' : 'live', { s: 11, f: stCol }));
  o.push(
    T(tx, ty + 24, `${state.chains.length} exploit chains hide ${d.vulns} zero-days. Find and patch them all.`, { s: 11, f: C.soft }),
  );

  const big = 24, small = 15;
  const stats = [
    { label: 'found', parts: [[String(d.hits), C.bright, big], [`/${d.vulns}`, C.dim, small]] },
    {
      label: 'probes',
      parts: state.probes < 10 ? [['0', C.mute, big], [String(state.probes), C.bright, big]] : [[String(state.probes), C.bright, big]],
    },
    { label: 'accuracy', parts: d.acc == null ? [['--', C.mute, big]] : [[String(d.acc), C.bright, big], ['%', C.dim, small]] },
    { label: 'unscanned', parts: [[String(d.fog), C.bright, big]] },
  ];
  let right = W - M;
  for (let i = stats.length - 1; i >= 0; i--) {
    const s = stats[i];
    const vw = s.parts.reduce((a, [t, , sz]) => a + measure(t, sz, 700), 0);
    const left = right - Math.max(vw, monoW(s.label, 11));
    o.push(T(left, 47, s.label, { s: 11, f: C.dim }));
    o.push(T(left, ty + 24, s.parts.map(([t, f, sz]) => `<tspan fill="${f}" font-size="${sz}">${esc(t)}</tspan>`).join(''), { fam: 'd', s: big, w: 700 }));
    right = left - 28;
  }
  o.push(`<path d="M${M} 94.5H${W - M}" stroke="url(#zds-rule)"/>`);
  return o.join('');
}

/* ---------- radar ---------- */

function cellSvg(ch, x, y, s) {
  const cx = x + s / 2, cy = y + s / 2;
  const box = (fill, stroke, extra = '') =>
    `<rect x="${x + 0.5}" y="${y + 0.5}" width="${s - 1}" height="${s - 1}" rx="2.5" fill="${fill}" stroke="${stroke}"${extra}/>`;
  if (ch === '.') return box('#060C13', '#0F2231');
  if (ch >= '1' && ch <= '8') {
    const k = Number(ch);
    return (
      box('#0B131C', C.amber, ` stroke-opacity="${r2(0.16 + 0.06 * k)}"`) +
      `<rect x="${x + 1}" y="${y + 1}" width="${s - 2}" height="${s - 2}" rx="2" fill="${C.amber}" fill-opacity="${r2(0.03 + 0.03 * k)}"/>` +
      T(cx, dispMid(cy, 19), ch, { fam: 'd', s: 19, w: 700, f: HEAT[k], a: 'middle' })
    );
  }
  if (ch === 'X')
    return (
      box('#2B0A13', C.red, ' stroke-width="1.4"') +
      `<rect x="${x + 1}" y="${y + 1}" width="${s - 2}" height="${s - 2}" rx="2" fill="url(#zds-hit)"/>` +
      `<use href="#zds-bug" x="${cx - 11}" y="${cy - 11}" width="22" height="22" color="${C.red}" filter="url(#zds-glow)"/>`
    );
  if (ch === 'P')
    return (
      box('#072219', C.green, ' stroke-opacity=".85"') +
      `<use href="#zds-shield" x="${cx - 10}" y="${cy - 10}" width="20" height="20" color="${C.green}"/>`
    );
  // unscanned: a raised, quiet tile
  return (
    box('#0C1824', '#183A52') +
    `<path d="M${x + 3} ${y + 1.5}H${x + s - 3}" stroke="#24526F" stroke-opacity=".7"/>` +
    `<rect x="${cx - 1}" y="${cy - 1}" width="2" height="2" fill="#23506A"/>`
  );
}

function radar(state, g, anim, uid) {
  const { rows, cols, gap, cell, gw, gh, S, gx, gy } = g;
  const o = [];
  const last = parseCoord(state.lastProbe);

  o.push(`<rect x="${S.x}" y="${S.y}" width="${S.w}" height="${S.h}" fill="url(#zds-scope)"/>`);
  const k = 14, R = S.x + S.w, B = S.y + S.h;
  o.push(
    `<path d="M${S.x} ${S.y + k}V${S.y}H${S.x + k}M${R - k} ${S.y}H${R}V${S.y + k}M${R} ${B - k}V${B}H${R - k}M${S.x + k} ${B}H${S.x}V${B - k}" fill="none" stroke="${C.cyan}" stroke-opacity=".5" stroke-width="1.5"/>`,
  );

  // graticule: the grid frame plus lines running down every gap
  let gr = `M${gx - 3.5} ${gy - 3.5}h${gw + 7}v${gh + 7}h${-(gw + 7)}Z`;
  for (let i = 1; i < cols; i++) gr += `M${gx + i * (cell + gap) - gap / 2} ${gy - 8}V${gy + gh + 8}`;
  for (let i = 1; i < rows; i++) gr += `M${gx - 8} ${gy + i * (cell + gap) - gap / 2}H${gx + gw + 8}`;
  o.push(`<path d="${gr}" fill="none" stroke="${C.cyan}" stroke-opacity=".1"/>`);

  // targeting line through the last probe; it shows in the gaps between tiles
  if (last) {
    const p = g.at(last.r, last.c);
    const cx = p.x + cell / 2, cy = p.y + cell / 2;
    o.push(`<path d="M${gx - 9} ${cy}H${gx + gw + 9}M${cx} ${gy - 9}V${gy + gh + 9}" stroke="${C.magenta}" stroke-opacity=".55"/>`);
  }

  for (let c = 0; c < cols; c++) {
    const x = gx + c * (cell + gap) + cell / 2;
    o.push(T(x, gy - 13, String(c + 1), { s: 11, f: last && last.c === c ? C.magenta : C.dim, a: 'middle' }));
  }
  for (let r = 0; r < rows; r++) {
    const y = gy + r * (cell + gap) + cell / 2;
    o.push(T(gx - 17, monoMid(y), ROW_NAMES[r], { s: 11, f: last && last.r === r ? C.magenta : C.dim, a: 'middle' }));
  }

  for (let r = 0; r < rows; r++)
    for (let c = 0; c < cols; c++) {
      const p = g.at(r, c);
      o.push(cellSvg(state.grid[r][c], p.x, p.y, cell));
    }

  if (last) {
    const p = g.at(last.r, last.c);
    const br = brackets(p.x, p.y, cell);
    o.push(`<path d="${br}" fill="none" stroke="${C.magenta}" stroke-width="2"/>`);
    if (anim)
      o.push(`<path class="${uid}-ping" d="${br}" fill="none" stroke="${C.magenta}" stroke-width="2" vector-effect="non-scaling-stroke"/>`);
  }

  if (anim) {
    const y0 = gy - 3 - 2;
    o.push(
      `<g clip-path="url(#zds-grid)"><g class="${uid}-sweep">` +
        `<rect x="${gx - 3}" y="${y0 - g.band}" width="${gw + 6}" height="${g.band}" fill="url(#zds-sweep)"/>` +
        `<rect x="${gx - 3}" y="${y0}" width="${gw + 6}" height="1.5" fill="${C.cyan}" fill-opacity=".5"/>` +
        `</g></g>`,
    );
  }

  // legend
  const x1 = gx - 24, x2 = gx + 146, y1 = B - 38, y2 = B - 17;
  const item = (x, cy, glyph, label) => glyph + T(x + 23, monoMid(cy), label, { s: 11, f: C.soft });
  o.push(
    item(x1, y1, `<use href="#zds-bug" x="${x1}" y="${y1 - 8}" width="16" height="16" color="${C.red}"/>`, 'live zero-day'),
    item(x2, y1, `<use href="#zds-shield" x="${x2}" y="${y1 - 8}" width="16" height="16" color="${C.green}"/>`, 'patched'),
    item(
      x1,
      y2,
      `<rect x="${x1 + 0.5}" y="${y2 - 7.5}" width="15" height="15" rx="2" fill="#0B131C" stroke="${C.amber}" stroke-opacity=".45"/>` +
        T(x1 + 8, dispMid(y2, 11), '2', { fam: 'd', s: 11, w: 700, f: C.amber, a: 'middle' }),
      'adjacent zero-days',
    ),
    item(x2, y2, `<path d="${brackets(x2 + 3, y2 - 5, 10, 2, 4)}" fill="none" stroke="${C.magenta}" stroke-width="1.6"/>`, 'last probe'),
  );
  return o.join('');
}

/* ---------- chains ---------- */

function chip(x, y, w, h, label, on) {
  const col = on ? C.green : C.mute;
  let pins = '';
  for (let i = 0; i < 6; i++) {
    const px = Math.round(x + 14 + i * ((w - 28) / 5));
    pins += `M${px} ${y - 4}v4M${px} ${y + h}v4`;
  }
  const body = `M${x + 5} ${y}H${x + w}V${y + h - 5}L${x + w - 5} ${y + h}H${x}V${y + 5}Z`;
  return (
    `<path d="${pins}" stroke="${col}" stroke-width="2"/>` +
    `<path d="${body}" fill="${on ? C.green : '#08121B'}" fill-opacity="${on ? 0.12 : 1}" stroke="${col}" stroke-width="1.2"/>` +
    (on
      ? `<circle cx="${x + 13}" cy="${y + h / 2}" r="3" fill="${C.green}" filter="url(#zds-glow)"/>`
      : `<use href="#zds-lock" x="${x + 7}" y="${y + h / 2 - 6}" width="12" height="12" color="${C.dim}"/>`) +
    T(x + w / 2 + 6, dispMid(y + h / 2, 12), esc(label), { fam: 'd', s: 12, w: 700, f: on ? C.green : C.dim, a: 'middle', ls: 2 })
  );
}

function chainRow(ch, cy, x0, x1) {
  const status = ch.hits >= ch.size ? 'patched' : ch.hits > 0 ? 'live' : 'hidden';
  const col = status === 'patched' ? C.green : status === 'live' ? C.red : C.text;
  const o = [];
  if (status !== 'hidden') o.push(`<rect x="${x0}" y="${cy - 15}" width="${x1 - x0}" height="30" fill="${col}" fill-opacity=".06"/>`);
  o.push(`<rect x="${x0}" y="${cy - 15}" width="2" height="30" fill="${status === 'hidden' ? C.mute : col}"/>`);
  o.push(T(x0 + 14, dispMid(cy, 15), esc(ch.id), { fam: 'd', s: 15, w: 600, f: col, ls: 0.5 }));

  const sx = x0 + 120, sw = 18, sg = 5, sh = 12;
  for (let i = 0; i < ch.size; i++) {
    const px = sx + i * (sw + sg), t = cy - sh / 2;
    const seg = `M${px + 3} ${t}H${px + sw}L${px + sw - 3} ${t + sh}H${px}Z`;
    o.push(
      i < Math.min(ch.hits, ch.size)
        ? `<path d="${seg}" fill="${status === 'patched' ? C.green : C.red}"${status === 'live' ? ' filter="url(#zds-glow)"' : ''}/>`
        : `<path d="${seg}" fill="#0D1E2B" stroke="#1E4560"/>`,
    );
  }
  const label = status === 'patched' ? 'patched' : status === 'live' ? `${ch.hits}/${ch.size} live` : 'hidden';
  o.push(T(x0 + 222, monoMid(cy), label, { s: 11, f: status === 'hidden' ? C.dim : col }));

  // a circuit trace wires each chain to the module it unlocks
  const chipW = 98, chipX = x1 - chipW;
  const t0 = x0 + 296, t1 = chipX - 5;
  o.push(
    status === 'patched'
      ? `<path d="M${t0} ${cy}H${t1}" stroke="${C.green}" stroke-width="1.5"/><circle cx="${t0}" cy="${cy}" r="2.5" fill="${C.green}"/>`
      : `<path d="M${t0 + 3} ${cy}H${t1}" stroke="${C.mute}" stroke-dasharray="2 3"/><circle cx="${t0}" cy="${cy}" r="2" fill="none" stroke="${C.mute}"/>`,
  );
  o.push(chip(chipX, cy - 12, chipW, 24, ch.module, status === 'patched'));
  return o.join('');
}

function chainsBlock(state, x0, x1) {
  const o = [];
  o.push(T(x0, TOP + 14, 'Exploit chains', { fam: 'd', s: 15, w: 600, f: C.bright, ls: 0.4 }));
  o.push(T(x0, TOP + 32, 'Hit every segment to patch a chain and install its module.', { s: 11, f: C.dim }));
  const rowTop = TOP + 46, rowH = 38;
  state.chains.forEach((ch, i) => o.push(chainRow(ch, rowTop + i * rowH + rowH / 2, x0, x1)));
  return { svg: o.join(''), bottom: rowTop + state.chains.length * rowH };
}

/* ---------- log ---------- */

function logBlock(state, d, x0, x1, top, anim, uid) {
  const o = [];
  const step = 20;
  const titleY = top + 34;
  const firstY = titleY + 28;
  const entries = state.log.slice(-Math.max(1, Math.floor((BOTTOM - 20 - firstY) / step)));
  const promptY = firstY + step * entries.length + 4;
  o.push(T(x0, titleY, 'Strike log', { fam: 'd', s: 15, w: 600, f: C.bright, ls: 0.4 }));

  const col = { n: x0, op: x0 + 28, coord: x0 + 134, type: x0 + 166, text: x0 + 236 };
  const maxText = Math.floor((x1 - col.text) / (MONO_ADV * 11));
  entries.forEach((e, i) => {
    const y = firstY + i * step;
    if (i === entries.length - 1 && isPlayer(e.op))
      o.push(
        `<rect x="${x0 - 10}" y="${y - 13}" width="${x1 - x0 + 18}" height="19" fill="${C.magenta}" fill-opacity=".07"/>` +
          `<rect x="${x0 - 10}" y="${y - 13}" width="2" height="19" fill="${C.magenta}"/>`,
      );
    const [label, lc] = LOG_TYPES[e.type] ?? [String(e.type), C.soft];
    o.push(T(col.n, y, pad(e.n ?? 0), { f: C.dim }));
    o.push(T(col.op, y, esc(clip(String(e.op ?? 'system'), 14)), { f: isPlayer(e.op) ? C.magenta : C.dim }));
    o.push(T(col.coord, y, esc(e.coord ?? '--'), { f: e.coord ? C.cyan : C.mute }));
    o.push(T(col.type, y, esc(label), { f: lc }));
    o.push(T(col.text, y, esc(clip(String(e.text ?? ''), maxText)), { f: C.soft }));
  });

  const msg = d.secured ? 'all chains patched. board secured.' : 'pick a coordinate below to fire a probe';
  o.push(T(col.n, promptY, '&gt;', { f: C.cyan }));
  o.push(T(col.op, promptY, msg, { f: C.bright }));
  const cx = col.op + monoW(msg, 11) + 3;
  o.push(
    `<rect${anim ? ` class="${uid}-cursor"` : ''} x="${r2(cx)}" y="${promptY - 9}" width="${r2(MONO_ADV * 11)}" height="11" fill="${C.cyan}"/>`,
  );
  return o.join('');
}

/* ---------- public ---------- */

export function altText(state) {
  const d = derive(state);
  const out = [
    `Zero-Day Strike board #${pad(state.board, 3)}: ${d.hits} of ${d.vulns} zero-days found, ` +
      `${d.patched.length} of ${state.chains.length} chains patched, ${d.fog} cells unscanned.`,
  ];
  const last = state.log[state.log.length - 1];
  if (last && isPlayer(last.op)) {
    const [label] = LOG_TYPES[last.type] ?? [last.type];
    out.push(`Last probe: ${last.coord} by ${last.op} (${label}${last.text ? `, ${last.text}` : ''}).`);
  } else out.push('No probes yet.');
  return out.join(' ');
}

export function renderBoard(state, opts = {}) {
  const anim = opts.animate !== false;
  const d = derive(state);
  const g = geometry(state);
  const uid = 'z' + hash(JSON.stringify(state));
  const last = parseCoord(state.lastProbe);
  let pingAt = null;
  if (last) {
    const cy = g.at(last.r, last.c).y + g.cell / 2;
    pingAt = (SWEEP_ACTIVE * (cy - (g.gy - 5))) / g.travel;
  }
  const chains = chainsBlock(state, RIGHT_X, W - M);
  const divY = chains.bottom + 16.5;
  const log = logBlock(state, d, RIGHT_X, W - M, divY, anim, uid);
  const alt = esc(altText(state));
  const F = framePath();

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${alt}">
<title>${alt}</title>
${defs(g, anim, uid, pingAt)}
<path d="${F}" fill="${C.bg}"/>
<g clip-path="url(#zds-frame)"><rect width="${W}" height="${H}" fill="url(#zds-dots)"/></g>
${header(state, d)}
${radar(state, g, anim, uid)}
${chains.svg}
<path d="M${RIGHT_X} ${divY}H${W - M}" stroke="${C.cyan}" stroke-opacity=".12"/>
${log}
<g clip-path="url(#zds-frame)"><rect width="${W}" height="${H}" fill="url(#zds-scan)"/><rect width="${W}" height="${H}" fill="url(#zds-vignette)"/></g>
<path d="${F}" fill="none" stroke="${C.cyan}" stroke-opacity=".28"/>
<path d="M1 ${CUT + 25}V${CUT + 1}L${CUT + 1} 1H${CUT + 41}M${W - 1} ${H - CUT - 25}V${H - CUT - 1}L${W - CUT - 1} ${H - 1}H${W - CUT - 41}" fill="none" stroke="${C.cyan}" stroke-width="2"/>
</svg>
`;
}

const isMain = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  const [file, ...flags] = process.argv.slice(2);
  if (!file) {
    console.error('usage: node render.mjs state.json [--static] [--alt]');
    process.exit(1);
  }
  const state = JSON.parse(readFileSync(file, 'utf8'));
  process.stdout.write(flags.includes('--alt') ? altText(state) + '\n' : renderBoard(state, { animate: !flags.includes('--static') }));
}
