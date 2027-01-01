// basin recorder: runs the real page (verse/sync.html, untouched) on a virtual clock, pours a stored feed into it at the live
// cadence, and posts one capture of the canvas per simulated second. Injected by serve.py before the page's own script.
//   h_run   name of the run (captures land in runs/<h_run>/)        h_secs  seconds of basin to record
//   h_fps   simulation steps per second (60, as a screen)             h_cap   captures per simulated second (1)
//   h_cad   seconds between feed frames (3, the spring's)             h_n     frames poured (default: every frame kinds.json lists)
//   h_from  first feed frame                                          h_meta  1: now.json carries kind (dream / waypoint / glide)
//   h_seed  seed of the page's Math.random (1802; the bubbles land elsewhere with another)       h_w  capture width in px (800)
//   h_light a,b,c,...: the light switched off at a seconds, on at b, off at c, ...      h_cap0  second of the first capture (0)
//   h_hand  a,b,u:v,u:v,...: a hand pressed into the water at a seconds and lifted at b, drawn through the points between at an even pace
//           (basin units: 0.5:0.5 is the drain, u to the right, v up). The page gets the pointer events a real hand sends.
// Without kinds.json the page has no prompts and so no bloom timing: the run stops there, loudly, with no meta.json.
(() => {
const q = new URLSearchParams(location.search), RUN = q.get('h_run'); if (!RUN) return;
const num = (k, d) => q.has(k) ? +q.get(k) : d;
const SECS = num('h_secs', 60), FPS = num('h_fps', 60), CAP = num('h_cap', 1), CAD = num('h_cad', 3), FROM = num('h_from', 0), META = num('h_meta', 0), CW = num('h_w', 800);
const LIGHT = q.has('h_light') ? q.get('h_light').split(',').map(Number) : []; let lightAt = 0;   // h_light=a,b,c,...: the light switched off at a seconds, on again at b, off at c, and so on
const HAND = q.has('h_hand') ? q.get('h_hand').split(',') : [], HA = +HAND[0], HB = +HAND[1], HP = HAND.slice(2).map((p) => p.split(':').map(Number)); let handIn = false;
function handStep(tv, canvas){                                       // the hand, one step: the pointer events of a press, a drag and a lift, on the page's own canvas
  if (HP.length < 1 || !(tv >= HA) || (!handIn && tv >= HB)) return;
  const box = document.getElementById('dry').style, bw = parseFloat(box.width), bh = parseFloat(box.height);   // the basin's rectangle as the page's layout() set it: 0.92 basin units wide, the drain at its centre
  const S = bw/0.92, x = Math.min(1, (tv - HA)/Math.max(1e-6, HB - HA))*(HP.length - 1), i = Math.min(HP.length - 2, Math.floor(x)), f = x - i;
  const [u, v] = HP.length < 2 ? HP[0] : [HP[i][0] + (HP[i + 1][0] - HP[i][0])*f, HP[i][1] + (HP[i + 1][1] - HP[i][1])*f];
  const ev = (type) => canvas.dispatchEvent(new PointerEvent(type, { clientX:parseFloat(box.left) + bw/2 + (u - 0.5)*S, clientY:parseFloat(box.top) + bh/2 - (v - 0.5)*S, pointerId:1, pointerType:'touch', isPrimary:true, bubbles:true }));
  if (tv >= HB) { ev('pointerup'); handIn = false; return; }
  ev('pointermove'); if (!handIn) { ev('pointerdown'); handIn = true; }
}
let N = num('h_n', Infinity);                                        // frames poured: from kinds.json once it loads (h_n overrides)
const realST = window.setTimeout.bind(window), realFetch = window.fetch.bind(window);
const T0 = 100000; let T = T0;                                  // virtual milliseconds
performance.now = () => T;
const D0 = Date.now(); Date.now = () => D0 + (T - T0);
let s = num('h_seed', 1802); Math.random = () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0)/4294967296; };
const timers = []; let tid = 1;
window.setTimeout = (f, ms = 0, ...a) => { timers.push({ id:tid, at:T + ms, f, a }); return tid++; };
window.setInterval = (f, ms = 0, ...a) => { timers.push({ id:tid, at:T + ms, f, a, every:Math.max(1, ms) }); return tid++; };
window.clearTimeout = window.clearInterval = (id) => { const i = timers.findIndex((t) => t.id === id); if (i >= 0) timers.splice(i, 1); };
let raf = null; window.requestAnimationFrame = (f) => { raf = f; return 1; };
Object.defineProperty(document, 'hidden', { get:() => false });

let KINDS = null;                                               // per feed frame: dream / waypoint / glide, and its words
const seqAt = () => Math.min(N - 1, FROM + Math.floor((T - T0)/1000/CAD));
window.fetch = (url, opt) => {
  const u = String(url instanceof URL ? url.href : url);
  if (!/now\.json/.test(u)) return realFetch(url, opt);
  const seq = seqAt(), k = KINDS ? KINDS[seq] : null, name = 'f' + String(seq).padStart(3, '0') + '.jpg';
  const j = { t:Date.now()/1000, seq, frame:name, small:name, prompt:k ? k.words : '', every:CAD, face:false, tap:true };
  if (META && k) { j.kind = k.kind; j.dream = k.kind === 'dream'; }
  return Promise.resolve({ ok:true, json:async () => j });
};
const RealImage = window.Image, pending = new Set(), srcOf = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
window.Image = function(){
  const im = new RealImage(); let done; const p = new Promise((r) => { done = r; });
  const end = () => realST(() => { pending.delete(p); done(); }, 0);          // after the page's own onload has run
  im.addEventListener('load', end); im.addEventListener('error', end);
  Object.defineProperty(im, 'src', { set(v){ pending.add(p); srcOf.set.call(im, v); }, get(){ return srcOf.get.call(im); } });
  return im;
};
const post = (path, body) => realFetch(path, { method:'POST', body });
window.addEventListener('error', (e) => post(`/log?run=${RUN}`, 'error: ' + e.message));

async function drive(){
  try { const r = await realFetch('/kinds.json'); if (!r.ok) throw new Error(await r.text()); KINDS = await r.json(); }
  catch (e) { post(`/log?run=${RUN}`, 'no kinds.json, so no prompts and no bloom timing; nothing recorded: ' + e); return; }
  if (!q.has('h_n')) N = KINDS.length;
  await new Promise((r) => realST(r, 400));
  const canvas = document.getElementById('c'), cap = document.createElement('canvas'), dt = 1000/FPS, total = Math.round(SECS*FPS), rows = [], w0 = new RealDate();
  cap.width = CW; cap.height = Math.round(CW*innerHeight/innerWidth); const cx = cap.getContext('2d');
  let nextCap = num('h_cap0', 0), n = 0;
  for (let i = 0; i <= total; i++) {
    T += dt;
    for (;;) { timers.sort((a, b) => a.at - b.at); if (!timers.length || timers[0].at > T) break;
      const t = timers.shift(); if (t.every) { t.at += t.every; timers.push(t); } try { t.f(...t.a); } catch (e) { post(`/log?run=${RUN}`, 'timer: ' + e); } }
    for (let k = 0; k < 12; k++) await null;                      // the page's own promise chains (the poll)
    while (pending.size) await Promise.all([...pending]);         // a frame lands in the step it was asked for
    if (window.__basin) while (lightAt < LIGHT.length && (T - T0)/1000 >= LIGHT[lightAt]) window.__basin.light(lightAt++ % 2 === 1);
    handStep((T - T0)/1000, canvas);
    const f = raf; raf = null; if (f) f(T);
    const tv = (T - T0)/1000;
    if (tv >= nextCap) { nextCap += 1/CAP;
      cx.drawImage(canvas, 0, 0, cap.width, cap.height);
      const blob = await new Promise((r) => cap.toBlob(r, 'image/jpeg', 0.86));
      await post(`/cap?run=${RUN}&n=${n}`, blob);
      const b = window.__basin || {}; rows.push({ n, t:+tv.toFixed(2), bloom:b.bloom || null, seq:b.seq, src:seqAt(), kind:KINDS[b.seq] ? KINDS[b.seq].kind : null }); n++; }   // kind: of the frame the page shows, not the one the feed offers next
    if (i % 20 === 0) await new Promise((r) => realST(r, 0));     // let the GPU catch up
  }
  await post(`/done?run=${RUN}`, JSON.stringify({ run:RUN, url:location.search, secs:SECS, fps:FPS, cad:CAD, wall:(new RealDate() - w0)/1000, w:innerWidth, h:innerHeight, dpr:devicePixelRatio, rows }));
}
const RealDate = Date;
addEventListener('load', () => realST(drive, 0));
})();
