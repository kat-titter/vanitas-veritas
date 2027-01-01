// Checks of harness.js with no browser, no feed and no page:   node --test code/basin_check/harness.test.mjs
//   the hand    pressed, drawn at an even pace in distance, lifted at its last point, even when it all falls inside one step
//   the light   each switch in its own second, any number of them, in any order
//   the stop    a parameter that cannot be read, or a recording that breaks, is logged and posts no meta.json
import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import test from 'node:test'; import vm from 'node:vm';
const SRC = readFileSync(new URL('./harness.js', import.meta.url), 'utf8');
function record(query, { breaks = false, feed = true } = {}){                              // one recording on stand-ins for the page: what it sent the canvas and the light, and what it posted, read only once it has gone quiet
  return new Promise((end) => {
    const r = { hand:[], light:[], logs:[], at:[], caps:0, done:false }; let load; const quiet = () => setTimeout(() => end(r), 80);
    const canvas = { getContext:() => ({ drawImage(){ if (breaks) throw new Error('lost context'); } }), toBlob(f){ r.caps++; f({}); }, dispatchEvent(e){ r.at.push([Math.round(e.x), Math.round(e.y)]); r.hand.push([e.type, +((e.x - 500)/1000 + 0.5).toFixed(3), +((375 - e.y)/1000 + 0.5).toFixed(3)]); } };
    const w = { location:{ search:'?h_run=t&h_secs=3&h_fps=10&h_cap0=2.9&' + query }, performance:{}, URL, URLSearchParams, Image:class {}, HTMLImageElement:class { get src(){ return ''; } set src(v){} }, innerWidth:920, innerHeight:920, devicePixelRatio:1,
      setTimeout:(f) => setTimeout(f, 0), addEventListener(type, f){ if (type === 'load') load = f; },
      PointerEvent:class { constructor(type, o){ if (!Number.isFinite(o.clientX + o.clientY)) throw new TypeError('not finite'); this.type = type; this.x = o.clientX; this.y = o.clientY; } },
      document:{ createElement:() => canvas, getElementById:(id) => id === 'dry' ? { style:{ left:'40px', top:'30px', width:'920px', height:'690px' } } : canvas },
      fetch:async (url, o) => { if (url.startsWith('/log')) { r.logs.push(o.body); quiet(); } if (url.startsWith('/done')) { r.done = true; quiet(); }
        return url === '/kinds.json' && !feed ? { ok:false, text:async () => 'no data.js' } : { ok:true, json:async () => [{ kind:'dream', words:'' }] }; } };
    w.window = w; w.__basin = { light:(on) => r.light.push([+((w.performance.now() - 100000)/1000).toFixed(1), on]) };
    vm.runInNewContext(SRC, w); load();
  });
}
test('no parameters: no hand, no switch', async () => { const r = await record(''); assert.deepEqual([r.hand, r.light, r.logs, r.caps, r.done], [[], [], [], 1, true]); });
test('the hand keeps an even pace over uneven points', async () => {
  const { hand } = await record('h_hand=1,2,0.3:0.5,0.4:0.5,0.7:0.5'), moves = hand.filter((e) => e[0] === 'pointermove').map((e) => e[1]);
  assert.deepEqual(moves, [0.3, 0.34, 0.38, 0.42, 0.46, 0.5, 0.54, 0.58, 0.62, 0.66, 0.7]);
  assert.deepEqual(hand.filter((e) => e[0] !== 'pointermove'), [['pointerdown', 0.3, 0.5], ['pointerup', 0.7, 0.5]]);
});
test('v is up, and a path turns its corners', async () => { const { hand } = await record('h_hand=1,2,0.3:0.3,0.3:0.5,0.5:0.5'); assert.deepEqual([hand[0], hand[6], hand.at(-1)], [['pointermove', 0.3, 0.3], ['pointermove', 0.3, 0.5], ['pointerup', 0.5, 0.5]]); });
test('a touch inside one step is pressed and lifted', async () => {
  const { hand } = await record('h_hand=1.01,1.09,0.3:0.5,0.4:0.5');
  assert.deepEqual(hand, [['pointermove', 0.3, 0.5], ['pointerdown', 0.3, 0.5], ['pointermove', 0.4, 0.5], ['pointerup', 0.4, 0.5]]);
});
test('a press between steps still starts at the first point', async () => {
  const { hand } = await record('h_hand=1.01,1.11,0.2:0.5,0.8:0.5');
  assert.deepEqual(hand, [['pointermove', 0.2, 0.5], ['pointerdown', 0.2, 0.5], ['pointermove', 0.74, 0.5], ['pointermove', 0.8, 0.5], ['pointerup', 0.8, 0.5]]);
});
test('the hand lands on the basin where the page put it', async () => { const { at } = await record('h_hand=1,2,0.5:0.5,0.6:0.7'); assert.deepEqual([at[0], at.at(-1)], [[500, 375], [600, 175]]); });   // the drain at the centre of a 920 x 690 basin set in by 40 and 30
test('one point, or the same point twice, holds still', async () => { for (const p of ['0.3:0.6', '0.3:0.6,0.3:0.6']) { const { hand } = await record('h_hand=1,1.5,' + p); assert.ok(hand.length > 4 && hand.every((e) => e[1] === 0.3 && e[2] === 0.6)); assert.equal(hand.at(-1)[0], 'pointerup'); } });
test('the light: off, on, off', async () => { assert.deepEqual((await record('h_light=0.5,1,2')).light, [[0.5, false], [1, true], [2, false]]); });
test('the light: times out of order keep their own state', async () => { assert.deepEqual((await record('h_light=1.5,0.5')).light, [[0.5, true], [1.5, false]]); });
test('a value that cannot be read stops the run', async () => {
  for (const bad of ['h_hand=1,2', 'h_hand=2,1,0.3:0.5', 'h_hand=1,2,0.3:0.5,0.4', 'h_hand=1,2,0.3:0.5,', 'h_hand=1,x,0.3:0.5', 'h_hand=,2,0.3:0.5', 'h_light=1,', 'h_light=off']) {
    const r = await record(bad); assert.deepEqual([r.done, r.caps], [false, 0], bad); assert.ok(r.logs[0].startsWith('stopped: cannot read ' + bad), r.logs[0]); assert.equal(r.hand.length + r.light.length, 0); }
});
test('a recording that breaks says so', async () => { const r = await record('', { breaks:true }); assert.equal(r.done, false); assert.match(r.logs[0], /^stopped: .*lost context/); });
test('a missing feed stops the run', async () => { const r = await record('', { feed:false }); assert.deepEqual([r.done, r.caps], [false, 0]); assert.match(r.logs[0], /^stopped: no kinds\.json.*no data\.js/); });
