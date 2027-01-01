// Checks of harness.js with no browser, no feed and no page:   node --test code/basin_check/harness.test.mjs
//   the hand    pressed, drawn at an even pace in distance, lifted at its last point, even when it all falls inside one step
//   the light   each switch in its own second, any number of them, in any order
//   the stop    a parameter that cannot be read, or a recording that breaks, is logged and posts no meta.json
import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import test from 'node:test'; import vm from 'node:vm';
const SRC = readFileSync(new URL('./harness.js', import.meta.url), 'utf8');
function record(query, breaks = false){                              // one recording on stand-ins for the page: what it sent the canvas and the light, and what it posted
  return new Promise((end) => {
    const hand = [], light = [], logs = []; let load;
    const canvas = { getContext:() => ({ drawImage(){ if (breaks) throw new Error('lost context'); } }), toBlob:(r) => r({}), dispatchEvent:(e) => hand.push([e.type, +(e.x/1000 + 0.04).toFixed(3), +((920 - e.y)/1000 + 0.04).toFixed(3)]) };
    const w = { location:{ search:'?h_run=t&h_secs=3&h_fps=10&h_cap0=2.9&' + query }, performance:{}, URL, URLSearchParams, Image:class {}, HTMLImageElement:class { get src(){ return ''; } set src(v){} }, innerWidth:920, innerHeight:920, devicePixelRatio:1,
      setTimeout:(f) => setTimeout(f, 0), addEventListener(type, f){ if (type === 'load') load = f; },
      PointerEvent:class { constructor(type, o){ if (!Number.isFinite(o.clientX + o.clientY)) throw new TypeError('not finite'); this.type = type; this.x = o.clientX; this.y = o.clientY; } },
      document:{ createElement:() => canvas, getElementById:(id) => id === 'dry' ? { style:{ left:'0px', top:'0px', width:'920px', height:'920px' } } : canvas },
      fetch:async (url, o) => { if (url.startsWith('/log')) { logs.push(o.body); end({ hand, light, logs, done:false }); } if (url.startsWith('/done')) end({ hand, light, logs, done:true }); return { ok:true, json:async () => [{ kind:'dream', words:'' }] }; } };
    w.window = w; w.__basin = { light:(on) => light.push([+((w.performance.now() - 100000)/1000).toFixed(1), on]) };
    vm.runInNewContext(SRC, w); load();
  });
}
test('no parameters: no hand, no switch', async () => { const r = await record(''); assert.deepEqual([r.hand, r.light, r.logs, r.done], [[], [], [], true]); });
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
test('one point, or the same point twice, holds still', async () => { for (const p of ['0.3:0.6', '0.3:0.6,0.3:0.6']) { const { hand } = await record('h_hand=1,1.5,' + p); assert.ok(hand.length > 4 && hand.every((e) => e[1] === 0.3 && e[2] === 0.6)); assert.equal(hand.at(-1)[0], 'pointerup'); } });
test('the light: off, on, off', async () => { assert.deepEqual((await record('h_light=0.5,1,2')).light, [[0.5, false], [1, true], [2, false]]); });
test('the light: times out of order keep their own state', async () => { assert.deepEqual((await record('h_light=1.5,0.5')).light, [[0.5, true], [1.5, false]]); });
test('a value that cannot be read stops the run', async () => {
  for (const bad of ['h_hand=1,2', 'h_hand=2,1,0.3:0.5', 'h_hand=1,2,0.3:0.5,0.4', 'h_hand=1,2,0.3:0.5,', 'h_hand=1,x,0.3:0.5', 'h_hand=,2,0.3:0.5', 'h_light=1,', 'h_light=off']) {
    const r = await record(bad); assert.equal(r.done, false, bad); assert.ok(r.logs[0].startsWith('stopped: cannot read ' + bad), r.logs[0]); assert.equal(r.hand.length + r.light.length, 0); }
});
test('a recording that breaks says so', async () => { const r = await record('', true); assert.equal(r.done, false); assert.match(r.logs[0], /^stopped: .*lost context/); });
