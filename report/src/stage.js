// A small three.js stage. World axes follow the simulator: x forward, y left, z up, metres.
import * as THREE from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer;
export const i16 = s => new Int16Array(bytes(s));
const u8 = s => new Uint8Array(bytes(s));
THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export class Stage {
  constructor(el, {ground = '#cfd3c8', sky = '#e6eae0', fov = 30} = {}) {
    this.el = el; this.dirty = true; this.shown = false; this.tick = null;
    const r = this.r = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
    el.prepend(r.domElement);
    const s = this.scene = new THREE.Scene(); s.background = new THREE.Color(sky); s.fog = new THREE.Fog(sky, 4, 14);
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), .04).texture; s.environmentIntensity = .5;
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshStandardMaterial({color: ground, roughness: 1}));
    this.floor.receiveShadow = true; s.add(this.floor);
    const sun = this.sun = new THREE.DirectionalLight('#fff6e6', 2.8); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, {left: -1, right: 1, top: 1, bottom: -1, far: 8}); sun.shadow.bias = -.0006; sun.shadow.normalBias = .004;
    s.add(sun, sun.target); this.light(0);
    this.cam = new THREE.PerspectiveCamera(fov, 1, .02, 60);
    this.ctl = new OrbitControls(this.cam, r.domElement); this.ctl.enableZoom = false; this.ctl.enablePan = false;
    this.ctl.maxPolarAngle = 1.52; this.ctl.addEventListener('change', () => this.dirty = true);
    r.domElement.style.touchAction = 'pan-y';
    this.ro = new ResizeObserver(() => this.size()); this.ro.observe(el); this.size();
    this.io = new IntersectionObserver(e => { this.shown = e[0].isIntersecting; this.dirty = true; }); this.io.observe(el);
    let last = 0;
    const loop = t => { const dt = Math.min(.1, (t - last) / 1000); last = t; if (this.shown && !window.__still) this.frame(dt); requestAnimationFrame(loop); };
    requestAnimationFrame(loop);
  }
  frame(dt) { if (this.tick && this.tick(dt)) this.dirty = true; if (this.dirty) { this.dirty = false; this.r.render(this.scene, this.cam); } }
  light(x) { this.sun.position.set(x + 1.4, -1.6, 2.8); this.sun.target.position.set(x, 0, 0); this.sun.target.updateMatrixWorld(); }
  size() { const w = this.el.clientWidth, h = this.el.clientHeight; if (!w || !h) return; this.r.setSize(w, h); this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); this.dirty = true; }
  look(pos, at) { this.cam.position.set(...pos); this.ctl.target.set(...at); this.ctl.update(); this.dirty = true; }
}

// ---------- CAD ----------
export function partMesh(p) {
  const v = i16(p.v), pos = new Float32Array(v.length);
  for (let i = 0; i < v.length; i++) pos[i] = v[i] / 10000;
  let g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(p.wide ? new Uint32Array(bytes(p.f)) : new Uint16Array(bytes(p.f)), 1));
  g = g.toNonIndexed(); g.computeVertexNormals();
  const [r, gr, b, a] = p.color, soft = a < 1;
  const m = new THREE.MeshStandardMaterial({color: new THREE.Color().setRGB(r, gr, b, THREE.SRGBColorSpace), roughness: .55, side: THREE.DoubleSide, transparent: soft, opacity: soft ? .28 : 1, depthWrite: !soft});
  const o = new THREE.Mesh(g, m); o.castShadow = !soft; o.receiveShadow = true; o.name = p.name; o.userData.base = m.opacity;
  return o;
}

// Which moving piece of the simulated bot carries a given CAD part.
function carrier(name) {
  let m;
  if ((m = name.match(/^(?:wheel|tire)_(left|right)$/))) return 'wheel_' + m[1];
  if (/^(reel_(axle|hub|arm|pulley)|rotor_|flap_(bar|collar)|tine_row)/.test(name)) return 'rotor';
  if (/^(arm_(left|right|shaft)|jaw_(rail|servo))$/.test(name)) return 'arm';
  if (name === 'jaw_left') return 'jaw_l';
  if (name === 'jaw_right') return 'jaw_r';
  if (name === 'trapdoor_floor') return 'door';
  return 'bot';
}
const SOFT = /^(flap_\d|lip$|tine_row)/;             // drawn from the simulation instead, since these bend

// ---------- replays ----------
const LOOK = {
  'cigarette butt': ['#e9a35a', '#f4efe2'], wrapper: ['#f2c431'], 'paper scrap': ['#ffffff'], 'crumpled paper': ['#f4f4ee'], 'bottle cap': ['#2f6fd6'], 'drink can': ['#d92b2b', '#d8dadd'],
  'crushed can': ['#c33'], 'plastic bottle': ['#8fc9ea'], 'paper cup': ['#fbfaf5', '#7a4a2b'], 'takeout bag': ['#c49a6c'], syringe: ['#e01e5a', '#ffffff'], 'glass shard': ['#3fae6a']};

function litter(name, g) {
  const c = LOOK[name] || ['#fff'], mat = (k, o) => new THREE.MeshStandardMaterial({color: k, roughness: .45, side: THREE.DoubleSide, ...o});
  const out = new THREE.Group(), add = (geo, m, z = 0) => { const q = new THREE.Mesh(geo, m); q.position.z = z; q.castShadow = true; q.receiveShadow = true; out.add(q); };
  const cyl = (a, b, h, n = 28) => new THREE.CylinderGeometry(a, b, h, n).rotateX(Math.PI / 2);
  const [a, b, d] = g.size;
  if (name === 'cigarette butt') { add(cyl(a, a, b * 1.1, 12), mat(c[0]), -b * .45); add(cyl(a, a, b * .9, 12), mat(c[1]), b * .55); }
  else if (name === 'drink can') { add(cyl(a, a, b * 1.8), mat(c[0], {metalness: .4})); add(cyl(a * .8, a, b * .1), mat(c[1], {metalness: .7}), b * .95); add(cyl(a, a * .8, b * .1), mat(c[1], {metalness: .7}), -b * .95); }
  else if (name === 'paper cup') { add(cyl(a, a * .78, b * 2), mat(c[0])); add(cyl(a * .96, a * .84, b), mat(c[1]), -b * .05); out.children[1].scale.set(1.02, 1.02, 1); }
  else if (name === 'plastic bottle') { const m = mat(c[0], {transparent: true, opacity: .75, roughness: .15}); add(new THREE.CapsuleGeometry(a, b * 1.6, 8, 22).rotateX(Math.PI / 2), m, -b * .15); add(cyl(a * .4, a * .4, a * .7), mat('#fff'), b + a * .55); add(cyl(a * 1.01, a * 1.01, b * .6), mat('#e8542f'), 0); }
  else if (name === 'syringe') { add(cyl(a, a, b * 1.3, 14), mat(c[1], {transparent: true, opacity: .8})); add(cyl(a * .55, a * .55, b * .6, 10), mat(c[0]), -b * .75); add(cyl(a * 1.4, a * 1.4, a * .5, 14), mat(c[0]), -b * 1.02); add(cyl(a * .12, a * .12, b * .4, 6), mat('#8b8f93'), b * .82); }
  else if (g.type === 'box') add(new THREE.BoxGeometry(2 * a, 2 * b, 2 * d), mat(c[0], name === 'glass shard' ? {transparent: true, opacity: .85, roughness: .1} : {}));
  else if (g.type === 'ellipsoid') { const q = new THREE.IcosahedronGeometry(1, 2), p = q.attributes.position; for (let i = 0; i < p.count; i++) { const k = 1 - .16 * Math.abs(Math.sin(p.getX(i) * 7 + p.getY(i) * 5) * Math.cos(p.getZ(i) * 6)); p.setXYZ(i, p.getX(i) * a * k, p.getY(i) * b * k, p.getZ(i) * d * k); } const n = q.toNonIndexed(); n.computeVertexNormals(); add(n, mat(c[0], {flatShading: true})); }
  else add(cyl(a, a, 2 * b), mat(c[0]));
  return out;
}

function prim(g) {
  const [a, b, d] = g.size; let q;
  if (g.type === 'box') q = new THREE.BoxGeometry(2 * a, 2 * b, 2 * d);
  else if (g.type === 'capsule') q = new THREE.CapsuleGeometry(a, 2 * b, 4, 10).rotateX(Math.PI / 2);
  else if (g.type === 'cylinder') q = new THREE.CylinderGeometry(a, a, 2 * b, 28).rotateX(Math.PI / 2);
  else if (g.type === 'sphere') q = new THREE.SphereGeometry(a, 20, 14);
  else q = new THREE.SphereGeometry(1, 20, 14).scale(a, b, d);
  return q;
}
const place = (o, g) => { o.position.set(...g.pos); o.quaternion.set(g.quat[1], g.quat[2], g.quat[3], g.quat[0]); return o; };

export class Replay {
  constructor(stage, data, models) {
    this.d = data; this.stage = stage; this.root = new THREE.Group(); stage.scene.add(this.root);
    this.pos = i16(data.pos); this.quat = i16(data.quat); this.n = data.bodies.length;
    this.bodies = data.bodies.map(b => { const g = new THREE.Group(); g.name = b; this.root.add(g); return g; });
    this.bot = data.bodies.indexOf('bot');
    const cad = models[data.design], at = n => data.bodies.indexOf(n);
    const litterMade = new Set();
    for (const g of data.geoms) {
      const isLitter = /^item\d/.test(g.part);
      if (isLitter) { if (!litterMade.has(g.part)) { litterMade.add(g.part); this.bodies[g.body].add(place(litter(data.names[+g.part.slice(4)], g), g)); } continue; }
      if (g.part === 'tray') continue;
      if (g.body >= 0 && cad) {
        const inRotor = /^(flex|lip)/.test(g.part) || g.part === '';       // bending pieces have no CAD twin
        if (!inRotor) continue;
      }
      const o = place(new THREE.Mesh(prim(g), new THREE.MeshStandardMaterial({color: new THREE.Color().setRGB(...g.rgba.slice(0, 3), THREE.SRGBColorSpace), roughness: .8, transparent: g.rgba[3] < .9, opacity: g.rgba[3]})), g);
      if (g.body < 0) { if (g.type === 'plane') continue; o.material.color.set('#bfc1ba'); this.slabs = true; }
      o.castShadow = g.body >= 0; o.receiveShadow = true; (g.body < 0 ? this.root : this.bodies[g.body]).add(o);
    }
    if (cad) {
      const by = {};
      for (const p of cad) {
        if (SOFT.test(p.name) || (data.kind === 'dump' && /^flag/.test(p.name))) continue;
        let c = carrier(p.name), i = at(c); if (i < 0) i = this.bot;
        const back = data.back && /^(front_wheel|caster_fork)/.test(p.name), key = i + '|' + back + p.color.join(); (by[key] ||= {i, back, ps: []}).ps.push(p);
      }
      for (const {i, back, ps} of Object.values(by)) {
        const ms = ps.map(partMesh), o = new THREE.Mesh(mergeGeometries(ms.map(m => m.geometry)), ms[0].material);
        o.castShadow = ms[0].castShadow; o.receiveShadow = true; o.position.set(...data.rest[i].map(v => -v)); if (back) o.position.x -= .099; this.bodies[i].add(o);
        // look through the side panels to see the litter inside
        if (/^side_/.test(ps[0].name)) { o.material.transparent = true; o.material.opacity = .42; o.material.depthWrite = false; o.castShadow = false; this.panel = o; }
      }
    }
    if (data.kind === 'dump' && models.station) for (const p of models.station) this.root.add(partMesh(p));
    if (data.field) this.root.add(this.terrain(data.field));
    this.floorZ = this.slabs ? -.02 : data.field ? -.012 : 0;
    this.t = 0; this.set(0);
  }
  terrain(f) {
    const z = u8(f.z), g = new THREE.PlaneGeometry(2 * f.size[0], 2 * f.size[1], f.cols - 1, f.rows - 1), p = g.attributes.position;
    for (let r = 0; r < f.rows; r++) for (let c = 0; c < f.cols; c++) p.setXYZ(r * f.cols + c, -f.size[0] + 2 * f.size[0] * c / (f.cols - 1), -f.size[1] + 2 * f.size[1] * r / (f.rows - 1), z[r * f.cols + c] / 255 * f.size[2]);
    const ix = g.index; for (let i = 0; i < ix.count; i += 3) { const a = ix.getX(i + 1); ix.setX(i + 1, ix.getX(i + 2)); ix.setX(i + 2, a); }
    g.computeVertexNormals();
    const o = new THREE.Mesh(g, new THREE.MeshStandardMaterial({color: '#7d9a55', roughness: 1})); o.position.set(...f.pos); o.receiveShadow = true; return o;
  }
  get length() { return (this.d.frames - 1) / this.d.fps; }
  set(t) {
    this.t = t; const f = Math.min(this.d.frames - 1, Math.max(0, t * this.d.fps)), a = Math.floor(f), b = Math.min(a + 1, this.d.frames - 1), k = f - a, n = this.n, P = this.pos, Q = this.quat;
    const qa = Replay.qa ||= new THREE.Quaternion(), qb = Replay.qb ||= new THREE.Quaternion();
    for (let i = 0; i < n; i++) {
      const u = (a * n + i), v = (b * n + i), o = this.bodies[i];
      o.position.set(...[0, 1, 2].map(j => (P[u * 3 + j] * (1 - k) + P[v * 3 + j] * k) / 5000));
      qa.set(Q[u * 4 + 1], Q[u * 4 + 2], Q[u * 4 + 3], Q[u * 4]).normalize(); qb.set(Q[v * 4 + 1], Q[v * 4 + 2], Q[v * 4 + 3], Q[v * 4]).normalize();
      o.quaternion.copy(qa).slerp(qb, k);
      o.visible = o.position.z > -.5;
    }
    this.frame = a; this.stage.dirty = true;
  }
  get x() { return this.bodies[this.bot].position.x; }
  count() { return this.d.caught.filter(c => c >= 0 && c <= this.frame).length; }
  free() { this.root.removeFromParent(); this.root.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); }); }
}
export {THREE};
