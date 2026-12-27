import {Stage, Replay, partMesh, THREE} from './stage.js';
const {pickup, scenes, patrol, cost, models, replays} = window.DATA;
const $ = s => document.querySelector(s), pc = v => Math.round(v * 100) + '%', usd = v => '$' + Math.round(v);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NAMES = {reel: 'Street Reel', rake: 'Rake', paddle: 'Paddle wheel', clam: 'Grabber', plow: 'Plow', 'first paddle': 'First paddle wheel', 'open reel': 'Open reel', 'wheels back': 'Street Reel, wheels back'};
const ORDER = ['reel', 'rake', 'paddle', 'clam', 'plow'];

// ---------- replays: one in the header, one with controls ----------
class Player {
  constructor(el, key, view) { this.stage = new Stage(el); this.view = view; this.play = !still; this.speed = 1; this.stage.tick = dt => this.step(dt); this.load(key); }
  load(key) {
    this.rep?.free(); this.key = key; const d = replays[key]; this.rep = new Replay(this.stage, d, models); this.hold = 0;
    this.stage.floor.position.z = this.rep.floorZ; this.stage.floor.material.color.set(d.field ? '#7d9a55' : '#cfd3c8');
    const v = this.view || {dump: [[-1.35, -1.25, 1.15], [-.12, 0, .2]], one: [[.95, -1.2, .62], [.05, 0, .16]]}[d.kind] || [[.95, -1.15, .62], [.12, 0, .1]];
    this.home = v; this.x0 = this.moves() ? this.rep.x : 0; this.stage.look([v[0][0] + this.x0, v[0][1], v[0][2]], [v[1][0] + this.x0, v[1][1], v[1][2]]); this.stage.light(this.x0);
    this.rep.set(d.kind === 'lane' ? .3 : 0); this.on?.();
  }
  seek(t) { this.rep.set(t); this.follow(); this.on?.(); }
  moves() { return this.rep.d.kind === 'lane' || this.key === 'jam'; }
  follow() { if (!this.moves()) return; const dx = this.rep.x - this.x0; this.x0 = this.rep.x; const s = this.stage; s.cam.position.x += dx; s.ctl.target.x += dx; s.ctl.update(); s.light(this.x0); }
  step(dt) {
    if (!this.play) return false;
    if (this.rep.t >= this.rep.length) { if ((this.hold += dt) > 1.6) { this.hold = 0; this.seek(this.rep.d.kind === 'lane' ? .3 : 0); } return true; }
    this.seek(Math.min(this.rep.length, this.rep.t + dt * this.speed)); return true;
  }
}
const hero = new Player($('#hero-stage'), 'reel_walk', [[1.12, -1.02, .5], [.08, 0, .13]]);
hero.on = () => $('#hero-count').textContent = `${hero.rep.count()} of ${hero.rep.d.names.length} pieces in the bin`;
hero.on();

const film = new Player($('#film-stage'), 'reel_park');
const sayFilm = {
  reel_walk: 'Slabs are up to 6 mm out of line. The front wheels climb first and carry the scoop with them.',
  reel_park: 'Lumpy ground, up to 12 mm. The scoop and flaps are cut into strips, so each strip follows the ground on its own.',
  rake_walk: 'Same slabs, same litter. Wires let flat paper slip through and catch on cans more often.',
  plow_walk: 'The cheapest idea: push litter instead of lifting it. It loses pieces at every edge and corner.',
  stuck: 'This was the final design until I tested whole blocks. The scoop caught on a 3 mm edge and the bot stayed there.',
  clam: 'Works one piece at a time, about 7 seconds each, and only if the camera aims well.',
  jam: 'A small wheel with four stubby paddles. The can is as big as the gap between paddles, so it gets stuck or pushed along.',
  dump: 'The bot drives onto the ramp, a pin releases the floor of the bin, and everything drops. Nobody touches it.'};
const pick = $('#film-pick');
pick.innerHTML = Object.entries(replays).map(([k, d]) => `<button data-k="${k}">${d.note}</button>`).join('');
const seek = $('#film-seek');
film.on = () => {
  const r = film.rep, d = r.d; seek.max = r.length; seek.value = r.t; seek.setAttribute('aria-valuetext', r.t.toFixed(1) + ' seconds');
  $('#film-count').textContent = `${r.count()} of ${d.names.length} ${d.kind === 'dump' ? 'in the tray' : 'picked up'}`;
  $('#film-time').textContent = r.t.toFixed(1) + ' s';
};
function show(k) {
  film.load(k); film.play = !still; label(); $('#film-say').textContent = sayFilm[k];
  pick.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === k));
}
const label = () => $('#film-play').textContent = film.play ? 'Pause' : 'Play';
pick.onclick = e => { const k = e.target.dataset.k; if (k) show(k); };
$('#film-play').onclick = () => { film.play = !film.play; if (film.play && film.rep.t >= film.rep.length) film.seek(.3); label(); };
$('#film-slow').onclick = e => { film.speed = film.speed === 1 ? .25 : 1; e.target.setAttribute('aria-pressed', film.speed !== 1); };
seek.oninput = () => { film.play = false; label(); film.seek(+seek.value); };
document.querySelectorAll('[data-show]').forEach(b => b.onclick = () => { show(b.dataset.show); $('#watch').scrollIntoView({behavior: still ? 'auto' : 'smooth'}); });
show('reel_park');

// ---------- bars ----------
const tip = $('#tip');
function hover(el) {
  el.addEventListener('pointermove', e => { const t = e.target.closest('[data-tip]'); tip.hidden = !t; if (t) { tip.textContent = t.dataset.tip; tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, e.clientX + 14) + 'px'; tip.style.top = e.clientY + 16 + 'px'; } });
  el.addEventListener('pointerleave', () => tip.hidden = true);
}
const bar = (name, v, o = {}) => `<div class="bar${o.lead ? ' lead' : ''}" data-tip="${o.tip || name + ': ' + pc(v)}"><span>${name}</span><i><b style="width:${v * 100}%"></b>${o.err ? `<u style="left:${Math.max(0, v - o.err) * 100}%;width:${(Math.min(1, v + o.err) - Math.max(0, v - o.err)) * 100}%"></u>` : ''}</i><em>${o.text || pc(v)}</em></div>`;
const L = scenes.lane, cell = (d, s) => L[d][s];
for (const [id, s] of [['#lane-walk', 'worn sidewalk'], ['#lane-park', 'bumpy park ground']])
  $(id).innerHTML = ['reel', ...(s[0] === 'b' ? ['wheels back'] : []), 'rake', 'paddle', 'plow'].map(d => bar(NAMES[d], cell(d, s).collected, {lead: d === 'reel' || d === 'wheels back', err: 1.96 * cell(d, s).std_err,
    tip: `${NAMES[d]}: ${pc(cell(d, s).collected)}, give or take ${Math.round(196 * cell(d, s).std_err)} points. ${cell(d, s).jams_per_lane.toFixed(1)} jams or stops per 3 m lane.`})).join('');
$('#fix-bars').innerHTML = bar('Before', cell('wheels back', 'worn sidewalk').collected) + bar('After', cell('reel', 'worn sidewalk').collected, {lead: true});
document.querySelectorAll('.bars').forEach(hover);

// ---------- item table: darker = more picked up ----------
const items = Object.keys(pickup.share), col = [...ORDER];
const shade = v => `background:color-mix(in oklab, var(--seq) ${Math.round(v * 88)}%, var(--card));color:${v > .68 ? 'var(--on-seq)' : 'var(--ink)'}`;
$('#heat').innerHTML = `<thead><tr><th scope="col">One piece at a time</th>${col.map(d => `<th scope="col">${NAMES[d]}</th>`).join('')}</tr></thead><tbody>` +
  items.map(i => `<tr><th scope="row" class="name">${i[0].toUpperCase() + i.slice(1)}${/syringe|glass/.test(i) ? ' <mark>hazard</mark>' : ''}</th>${col.map(d => { const v = pickup.designs[d].items[i], r = pickup.designs[d].range[i]; return `<td style="${shade(v)}" data-tip="${NAMES[d]}, ${i}: ${pc(v)} of ${pickup.trials_per_item} tries. True rate likely ${pc(r[0])} to ${pc(r[1])}.">${pc(v)}</td>`; }).join('')}</tr>`).join('') +
  `<tr class="sum"><th scope="row" class="name">Typical street mix</th>${col.map(d => `<td>${pc(pickup.designs[d].mix)}</td>`).join('')}</tr></tbody>`;
hover($('#heat'));

// ---------- CAD ----------
const cad = new Stage($('#cad-stage'), {ground: '#dfe2d8', sky: '#edf0e8'});
let shownParts = [], explode = 0, glass = false, which;
const PRETTY = n => n.replace(/_(left|right|\d+)(?=_|$)/g, '').replace(/_/g, ' ');
function loadCad(name) {
  which = name; shownParts.forEach(o => { o.removeFromParent(); o.geometry.dispose(); o.material.dispose(); });
  shownParts = models[name].map(partMesh); const box = new THREE.Box3();
  for (const o of shownParts) { cad.scene.add(o); o.geometry.computeBoundingBox(); o.userData.c = o.geometry.boundingBox.getCenter(new THREE.Vector3()); if (!/flag/.test(o.name)) box.union(o.geometry.boundingBox); }
  const c = cad.center = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3()).length(), k = innerWidth < 700 ? 1.35 : 1;
  cad.floor.position.z = 0; cad.look([c.x + s * 1.35 * k, c.y - s * 1.45 * k, c.z + s * .8 * k], [c.x, c.y, c.z]); spread();
  document.querySelectorAll('#cad-pick button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === name));
  $('#cad-say').textContent = CADSAY[name];
}
function spread() {
  for (const o of shownParts) {
    const d = o.userData.c.clone().sub(cad.center).multiplyScalar(explode * 1.3); d.z = Math.max(0, d.z + explode * .12); o.position.copy(d);
    const ghost = glass && /^(side|bulkhead|tail|hood|hopper_lid|dry_box_lid)/.test(o.name); o.material.transparent = ghost || o.userData.base < 1; o.material.opacity = ghost ? .16 : o.userData.base; o.material.depthWrite = !o.material.transparent; o.castShadow = !o.material.transparent;
  }
  cad.dirty = true;
}
const CADSAY = {
  reel: 'My pick. Two wide flaps on open arms, like the reel on a grain harvester, push litter up a curved scoop. Nothing in the middle to wedge a can.',
  rake: 'Three rows of spring wires on a pipe. Cheap to repair, but bags and paper wrap around it.',
  paddle: 'A pipe with two broad rubber paddles. Simple, but bottles jam against the pipe.',
  clam: 'Two jaws on an arm. The best at choosing one thing and leaving the rest, and the slowest.',
  plow: 'No pickup at all. It herds litter to a pile for a person to collect.',
  station: 'Two ramps, a tray and a printed tag. The pin opens the bin floor as the bot rolls over it.'};
$('#cad-pick').innerHTML = [...ORDER, 'station'].map(k => `<button data-k="${k}">${NAMES[k] || 'Drop-off station'}</button>`).join('');
$('#cad-pick').onclick = e => e.target.dataset.k && loadCad(e.target.dataset.k);
$('#cad-explode').oninput = e => { explode = +e.target.value; spread(); };
$('#cad-glass').onclick = e => { glass = !glass; e.target.setAttribute('aria-pressed', glass); spread(); };
const ray = new THREE.Raycaster();
$('#cad-stage').addEventListener('pointermove', e => {
  const b = e.currentTarget.getBoundingClientRect(); ray.setFromCamera(new THREE.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), cad.cam);
  const h = ray.intersectObjects(shownParts).find(q => q.object.material.opacity > .5); $('#cad-name').textContent = h ? PRETTY(h.object.name) : 'Point at a part to see its name';
});
loadCad('reel'); $('#cad-name').textContent = 'Point at a part to see its name. Drag to turn it.';

// ---------- patrol map ----------
const cv = $('#map'), cx = cv.getContext('2d'), M = patrol.maps, MODE = {bounce: 'Bounce around', lanes: 'Straight lanes, no camera', 'lanes+tags': 'Lanes with printed tags', scout: 'Tags, and go to litter it sees'};
const probe = document.body.appendChild(document.createElement('i'));
let place = 'sidewalk', mode = 'scout', now = 0, mapPlay = !still, mapSeen = false;
const mapTo = 3600;
function segs(name, id, opts, get, set) { const el = $(id); const paint = () => el.innerHTML = Object.entries(opts).map(([k, v]) => `<button data-k="${k}" aria-pressed="${k === get()}">${v}</button>`).join(''); el.onclick = e => { if (e.target.dataset.k) { set(e.target.dataset.k); paint(); now = 0; patrolBars(); draw(); } }; paint(); }
function draw() {
  const d = devicePixelRatio || 1, W = cv.clientWidth, P = patrol.places[place], m = M[place][mode];
  // a 100 m sidewalk is folded into rows so it fits
  const rows = place === 'sidewalk' ? (W < 560 ? 5 : 4) : 1, seg = P.length / rows, pad = 14, s = (W - 2 * pad) / seg, rowH = P.width * s, gap = 16, H = rows * rowH + (rows - 1) * gap + 2 * pad;
  if (cv.width !== Math.round(W * d) || cv.height !== Math.round(H * d)) { cv.style.height = H + 'px'; cv.width = Math.round(W * d); cv.height = Math.round(H * d); }
  cx.setTransform(d, 0, 0, d, 0, 0); cx.clearRect(0, 0, W, H);
  const C = n => { probe.style.color = `var(${n})`; return getComputedStyle(probe).color; }, clampX = x => Math.max(0, Math.min(P.length - .001, x));
  const at = (x, y) => { const r = Math.floor(clampX(x) / seg); return [pad + (x - r * seg) * s, pad + r * (rowH + gap) + rowH - y * s, r]; };
  for (let r = 0; r < rows; r++) { cx.fillStyle = C(place === 'park' ? '--map-park' : '--map-walk'); cx.fillRect(pad, pad + r * (rowH + gap), seg * s, rowH); }
  cx.fillStyle = C('--map-tree'); for (const t of m.trees) { const [x, y] = at(...t); cx.beginPath(); cx.arc(x, y, Math.max(4, .3 * s), 0, 7); cx.fill(); }
  const T = m.track, k = T.findIndex(p => p[0] > now), upto = k < 0 ? T.length : k;
  // swept path, in the bot's true width
  cx.strokeStyle = C('--map-path'); cx.lineWidth = Math.max(2, .3 * s); cx.lineCap = cx.lineJoin = 'round'; cx.beginPath(); let pr = -1;
  for (let i = 0; i < upto; i++) { const [x, y, r] = at(T[i][1], T[i][2]); r === pr ? cx.lineTo(x, y) : cx.moveTo(x, y); pr = r; } cx.stroke();
  const got = new Map(m.picks.map(([t, j]) => [j, t]));
  let n = 0; m.xy.forEach((q, j) => { const [x, y] = at(...q), t = got.get(j), done = t !== undefined && t <= now; n += done; if (done) return; cx.fillStyle = C('--accent'); cx.beginPath(); cx.arc(x, y, 3.6, 0, 7); cx.fill(); cx.lineWidth = 1.5; cx.strokeStyle = C('--card'); cx.stroke(); });
  if (mode !== 'bounce' && mode !== 'lanes') { cx.fillStyle = C('--ink'); for (const t of m.tags) { const [x, y] = at(...t); cx.fillRect(x - 2.5, y - 2.5, 5, 5); } }
  const p = T[Math.max(0, upto - 1)], [x, y] = at(p[1], p[2]); cx.save(); cx.translate(x, y); cx.rotate(-p[3]); const z = Math.max(9, .5 * s); cx.fillStyle = C('--bot'); cx.strokeStyle = C('--card'); cx.lineWidth = 2; cx.beginPath(); cx.roundRect(-z * .6, -z * .42, z * 1.2, z * .84, z * .2); cx.fill(); cx.stroke(); cx.restore();
  const lost = m.lost && now > T.at(-1)[0];
  $('#map-now').textContent = `${Math.min(60, Math.floor(now / 60))} min: ${n} of ${m.xy.length} pieces${lost ? '. The bot wandered off its patch and needs a person.' : ''}`;
  $('#map-seek').value = now;
}
function patrolBars() {
  const c = patrol.cells[place];
  $('#patrol-bars').innerHTML = Object.keys(MODE).map(k => bar(MODE[k], c[k].collected, {lead: k === 'scout', text: pc(c[k].collected) + (c[k].lost ? ', lost' : ''),
    tip: `${MODE[k]}: ${pc(c[k].low)} to ${pc(c[k].high)} over ${patrol.runs} runs. Got lost in ${c[k].lost} of ${patrol.runs}.`})).join('');
}
segs('place', '#map-place', {sidewalk: '100 m of sidewalk', park: 'Park corner, 30 by 20 m'}, () => place, v => place = v);
segs('mode', '#map-mode', MODE, () => mode, v => mode = v);
patrolBars(); new ResizeObserver(draw).observe(cv.parentElement); draw();
new IntersectionObserver(e => mapSeen = e[0].isIntersecting).observe(cv);
$('#map-play').onclick = e => { mapPlay = !mapPlay; e.target.textContent = mapPlay ? 'Pause' : 'Play'; };
$('#map-play').textContent = mapPlay ? 'Pause' : 'Play';
$('#map-seek').oninput = e => { now = +e.target.value; mapPlay = false; $('#map-play').textContent = 'Play'; draw(); };
let was = 0; const run = t => { const dt = Math.min(.1, (t - was) / 1000); was = t; if (mapPlay && mapSeen && !window.__still) { now = now >= mapTo ? 0 : Math.min(mapTo, now + dt * 120); draw(); } requestAnimationFrame(run); }; requestAnimationFrame(run);
new MutationObserver(draw).observe(document.documentElement, {attributes: true}); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', draw);

// ---------- cost ----------
const GROUP = [['Motors and drivers', /motor|servo/i], ['Battery and power', /cell|battery|converter|stop button/i], ['Camera and sensors', /cam board|sensor|expander/i], ['Body, sheet and prints', /plastic|filament|vinyl|tube|mast|rod|bearing|belt|screws|tines/i], ['Import duty and shipping', /duty|shipping/i]];
const G = cost.designs.reel.rows, sum = (i, re) => G.filter(r => re.test(r[0]) && !(re.source.startsWith('motor') && /duty/.test(r[0]))).reduce((a, r) => a + r[i], 0);
const used = new Set(), grp = GROUP.map(([n, re]) => { const rs = G.filter(r => !used.has(r) && re.test(r[0])); rs.forEach(r => used.add(r)); return [n, rs.reduce((a, r) => a + r[2], 0), rs.reduce((a, r) => a + r[3], 0)]; });
const top = cost.designs.reel.one;
$('#cost-stack').innerHTML = [[1, 'Building one'], [2, 'Each, buying for 1,000']].map(([i, n]) => `<div class="stack-row"><span>${n}</span><div style="width:${100 * grp.reduce((a, g) => a + g[i], 0) / top}%">${grp.map((g, k) => `<b class="c${k}" style="flex:${g[i]}" data-tip="${g[0]}: $${g[i].toFixed(2)}"></b>`).join('')}</div><em>${usd(i === 1 ? cost.designs.reel.one : cost.designs.reel.bulk)}</em></div>`).join('') + `<div class="goal" style="--x:${50 / top}"><span>$50 goal</span></div>`;
$('#cost-key').innerHTML = grp.map((g, k) => `<li><i class="c${k}"></i>${g[0]} <b>$${g[2].toFixed(0)}</b></li>`).join('');
hover($('#cost-stack'));
$('#bom').innerHTML = `<thead><tr><th>Part</th><th>Qty</th><th>One bot</th><th>At 1,000</th><th>Price at 1,000 is</th></tr></thead><tbody>` + G.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>$${r[2].toFixed(2)}</td><td>$${r[3].toFixed(2)}</td><td>${r[5].startsWith('seen') ? 'a price I saw' : r[5] === 'same' ? 'duty rate I saw' : 'my estimate'}</td></tr>`).join('') + `<tr class="sum"><td>Total</td><td></td><td>$${cost.designs.reel.one.toFixed(2)}</td><td>$${cost.designs.reel.bulk.toFixed(2)}</td><td></td></tr></tbody>`;
$('#all-cost').innerHTML = `<thead><tr><th>Design</th><th>Building one</th><th>Each at 1,000</th></tr></thead><tbody>` + ORDER.map(d => `<tr><td>${NAMES[d]}</td><td>${usd(cost.designs[d].one)}</td><td>${usd(cost.designs[d].bulk)}</td></tr>`).join('') + '</tbody>';

window.TB = {hero, film, cad, show, loadCad, draw, map: (p, m, t) => { place = p; mode = m; now = t; mapPlay = false; patrolBars(); draw(); }, explode: v => { explode = v; spread(); }};
