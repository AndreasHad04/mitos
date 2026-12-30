import * as THREE from 'three';
import {OrbitControls} from './OrbitControls.js';

const $ = id => document.getElementById(id);
const VERSION = 4;
sessionStorage.removeItem('lost');
const files = {}, state = {key: '', view: 'scroll', lines: true};
let shown = null;       // the scroll on the screen

// a file that didn't come is asked for again, five times, later each time
async function again(f) {
  for (let q = 0; ; q++) {
    try { return await f(q); }
    catch (e) { if (q === 5) throw e; }
    await new Promise(r => setTimeout(r, 300 * 2 ** q));
  }
}

// The lines of one scroll, the longest first. By line: points, chances and length, then by point its place, as steps from
// the point before (the low bytes of all of them, then the high ones), and its turn
async function load(key) {
  if (files[key]) return files[key];
  const [head, body] = await Promise.all(['json', 'bin.gz'].map(x => again(async () => {
    const r = await fetch(`data/${key}.${x}?v=${VERSION}`);
    if (!r.ok) throw Error(r.status);
    return r.blob();
  })));
  const s = JSON.parse(await head.text()), n = s.lines, p = s.points;
  const raw = new Uint8Array(await new Response(body.stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
  s.count = new Uint16Array(raw.buffer, 0, n);
  s.mm = new Uint16Array(raw.buffer, 2 * n, n);
  s.number = new Uint16Array(raw.buffer, 4 * n, n);
  s.low = raw.subarray(6 * n, 7 * n);
  s.mean = raw.subarray(7 * n, 8 * n);
  s.first = new Uint32Array(n + 1);
  for (let i = 0; i < n; i++) s.first[i + 1] = s.first[i] + s.count[i];
  s.at = new Uint16Array(4 * p);        // x y z in steps from the corner of the scroll, and the turn
  for (let a = 0; a < 3; a++) {
    const low = 8 * n + 2 * a * p, high = low + p;
    for (let i = 0; i < n; i++) for (let k = s.first[i], v = 0; k < s.first[i + 1]; k++) s.at[4 * k + a] = v = v + raw[low + k] + 256 * raw[high + k] & 65535;
  }
  for (let k = 0, turn = 8 * n + 6 * p; k < p; k++) s.at[4 * k + 3] = raw[turn + k];
  s.middle = new THREE.Vector3(...s.lo.map((v, a) => (v + s.hi[a]) / 2));
  s.radius = Math.hypot(...s.lo.map((v, a) => s.hi[a] - v)) / 2;
  return files[key] = s;
}
const place = (s, k) => [0, 1, 2].map(a => s.lo[a] + s.at[4 * k + a] * s.step);

// one run of colours from the core to the outside, equally bright, as red green blue from 0 to 1
function ramp(a) {
  const h = (28 + 282 * a) * Math.PI / 180, L = .8 - .12 * a, u = .135 * Math.cos(h), v = .135 * Math.sin(h);
  const l = (L + .3963377774 * u + .2158037573 * v) ** 3, m = (L - .1055613458 * u - .0638541728 * v) ** 3, s = (L - .0894841775 * u - 1.291485548 * v) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
    -.0041960863 * l - .7034186147 * m + 1.707614701 * s].map(c => Math.min(Math.max(c, 0), 1)).map(c => c < .0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - .055);
}
const steps = [...Array(256).keys()].map(i => ramp(i / 255).map(c => Math.round(255 * c)));
const colours = new THREE.DataTexture(new Uint8Array(steps.flatMap(c => [...c, 255])), 256, 1);
colours.magFilter = colours.minFilter = THREE.LinearFilter;
colours.needsUpdate = true;
$('run').style.background = `linear-gradient(90deg, ${steps.filter((_, i) => i % 15 === 0).map(c => `rgb(${c})`).join()})`;

// the scroll in space
const canvas = $('three');
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(35, 1, 100, 1e6);
camera.up.set(0, 0, -1);
const gl = new THREE.WebGLRenderer({canvas, antialias: true, preserveDrawingBuffer: true});
gl.setClearColor(0x0e0e0e);
const turnIt = new OrbitControls(camera, canvas);
turnIt.addEventListener('change', draw);
const SURE = [.82, .98];
const look = () => new THREE.ShaderMaterial({
  uniforms: {
    from: {value: 0}, to: {value: 999}, core: {value: 0}, outside: {value: 99}, colours: {value: colours}, mode: {value: 0},
    sure: {value: new THREE.Vector2(...SURE)}, near: {value: 0}, far: {value: 1}
  },
  vertexShader: `
    attribute vec4 at, own;
    uniform float core, outside, near, far;
    uniform vec2 sure;
    uniform int mode;
    uniform sampler2D colours;
    varying vec3 colour;
    varying float turn, fade;
    void main() {
      turn = at.w;
      colour = mode == 0 ? texture2D(colours, vec2((turn - core) / max(outside - core, 1.) * .996 + .002, .5)).rgb
        : mode == 1 ? mix(vec3(.85, .32, .2), vec3(.45, .85, .6), smoothstep(sure.x, sure.y, own.x / 200.))
        : mix(vec3(.32, .36, .45), vec3(1., .82, .42), smoothstep(8., 80., own.y));
      vec4 p = modelViewMatrix * vec4(at.xyz, 1.);
      fade = 1. - .72 * clamp((-p.z - near) / (far - near), 0., 1.);
      gl_Position = projectionMatrix * p;
    }`,
  fragmentShader: `
    uniform float from, to;
    varying vec3 colour;
    varying float turn, fade;
    void main() {
      if (turn < from - .5 || turn > to + .5) discard;
      gl_FragColor = vec4(colour * fade, 1.);
    }`
});
const mark = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({color: 0xffffff, depthTest: false}));
mark.frustumCulled = false;
scene.add(mark);

function build(s) {
  if (s.object) return s.object;
  const n = s.points, g = new THREE.BufferGeometry(), own = new Uint8Array(4 * n), index = new Uint32Array(2 * (n - s.lines));
  let k = 0;
  s.last = new Uint32Array(s.lines);
  for (let i = 0; i < s.lines; i++) {
    for (let p = s.first[i]; p < s.first[i + 1]; p++) {
      own[4 * p] = s.mean[i];
      own[4 * p + 1] = Math.min(s.mm[i] / 10, 255);
      if (p + 1 < s.first[i + 1]) {
        index[k++] = p;
        index[k++] = p + 1;
      }
    }
    s.last[i] = k;
  }
  g.setAttribute('at', new THREE.BufferAttribute(s.at, 4));
  g.setAttribute('own', new THREE.BufferAttribute(own, 4));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  s.object = new THREE.LineSegments(g, look());
  s.object.position.set(...s.lo);
  s.object.scale.setScalar(s.step);
  s.object.frustumCulled = false;
  return s.object;
}

// lines are sorted by length, so the shortest ones are left out by drawing fewer
function howMany(s, mm) {
  let a = 0, b = s.lines;
  while (a < b) {
    const m = (a + b) >> 1;
    [a, b] = s.mm[m] >= mm * 10 ? [m + 1, b] : [a, m];
  }
  return a;
}

let asked = false;
function draw() {
  if (asked) return;
  asked = true;
  requestAnimationFrame(() => {
    asked = false;
    const c = state.view === 'flat' ? $('flat') : canvas;
    const w = c.clientWidth, h = c.clientHeight, r = Math.min(devicePixelRatio, 2);
    if (state.view === 'flat') return drawFlat(w, h, r);
    if (!shown) return;
    gl.setPixelRatio(r);
    gl.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    const d = camera.position.distanceTo(shown.middle), u = shown.object.material.uniforms;
    u.near.value = Math.max(d - shown.radius, 0);
    u.far.value = d + shown.radius;
    gl.render(scene, camera);
  });
}

function home(s) {
  const wide = canvas.clientWidth / canvas.clientHeight;
  turnIt.target.copy(s.middle);
  camera.position.copy(s.middle).add(new THREE.Vector3(.8, -1.9, -1.6).normalize().multiplyScalar(s.radius * (wide < 1 ? 5.4 : 3.35)));
  camera.near = s.radius / 200;
  camera.far = s.radius * 20;
  turnIt.update();
}

// a turn laid flat
const flat = {x: 0, y: 0, z: 1, picture: null, ctx: $('flat').getContext('2d')};
const mix = (a, b, u) => `rgb(${a.map((v, k) => Math.round(255 * (v + (b[k] - v) * u)))})`;
const smooth = (a, b, v) => {
  const u = Math.min(Math.max((v - a) / (b - a), 0), 1);
  return u * u * (3 - 2 * u);
};
// the same choice of colours as in the scroll, on one turn every line gets its own
function paint(s, i) {
  const mode = $('colour').value;
  return mode === '1' ? mix([.85, .32, .2], [.45, .85, .6], smooth(...SURE, s.mean[i] / 200))
    : mode === '2' ? mix([.45, .55, .8], [1, .82, .42], smooth(8, 80, s.mm[i] / 10)) : `hsl(${(i * 137.5) % 360} 85% 62%)`;
}
function drawFlat(w, h, r) {
  const c = $('flat'), g = flat.ctx;
  c.width = w * r;
  c.height = h * r;
  g.setTransform(r, 0, 0, r, 0, 0);
  g.fillStyle = '#0e0e0e';
  g.fillRect(0, 0, w, h);
  if (!shown || !flat.picture) return;
  g.setTransform(r * flat.z, 0, 0, r * flat.z, r * flat.x, r * flat.y);
  g.imageSmoothingEnabled = flat.z < 3;
  g.drawImage(flat.picture, 0, 0);
  if (!state.lines) return;
  g.lineWidth = Math.max(1.5 / flat.z, .8);
  for (const l of shown.on_flat) {
    if (shown.mm[l[0]] < 10 * $('least').value) continue;
    g.strokeStyle = l === flat.picked ? '#fff' : paint(shown, l[0]);
    g.beginPath();
    for (let k = 1; k < l.length; k += 2) k === 1 ? g.moveTo(l[1], l[2]) : g.lineTo(l[k], l[k + 1]);
    g.stroke();
  }
}
function fit() {
  const c = $('flat'), [w, h] = shown.flat, W = c.clientWidth, H = c.clientHeight - (W < 1100 ? $('tip').offsetHeight + 24 : 0);
  flat.z = Math.min(W / w, H / h) * .96;
  flat.x = (W - w * flat.z) / 2;
  flat.y = (H - h * flat.z) / 2;
}
function zoom(x, y, f) {
  const z = Math.min(Math.max(flat.z * f, .05), 12);
  flat.x = x - (x - flat.x) * z / flat.z;
  flat.y = y - (y - flat.y) * z / flat.z;
  flat.z = z;
  draw();
}

function card(s, i) {
  const p = s.first[i], q = s.first[i + 1] - 1, zyx = k => place(s, k).reverse().map(Math.round).join(' ');
  const t = [s.at[4 * p + 3], s.at[4 * q + 3]], name = `${s.name}_t${`${t[0]}`.padStart(3, 0)}_flat_${`${s.number[i]}`.padStart(5, 0)}`;
  $('card').innerHTML = `<b>${s.scroll}, turn ${t[0]}${t[1] !== t[0] ? ' to ' + t[1] : ''}</b>${(s.mm[i] / 10).toFixed(1)} mm, mean chance ${(s.mean[i] / 200).toFixed(2)}, lowest ${(s.low[i] / 200).toFixed(2)}<br>from z y x <code>${zyx(p)}</code><br>to z y x <code>${zyx(q)}</code><br><code>${name}</code>`;
  $('card').hidden = false;
  $('start').hidden = true;      // both stand in the same corner
}

// a click takes the nearest line on the screen
function pick(x, y) {
  const s = shown, w = canvas.clientWidth, h = canvas.clientHeight, from = +$('from').value, to = +$('to').value;
  const m = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(s.object.matrixWorld).elements;
  let best = -1, least = 81;
  for (let i = 0, n = howMany(s, $('least').value); i < n; i++) for (let p = 4 * s.first[i]; p < 4 * s.first[i + 1]; p += 4) {
    if (s.at[p + 3] < from || s.at[p + 3] > to) continue;
    const X = s.at[p], Y = s.at[p + 1], Z = s.at[p + 2], W = m[3] * X + m[7] * Y + m[11] * Z + m[15];
    const u = ((m[0] * X + m[4] * Y + m[8] * Z + m[12]) / W + 1) * w / 2 - x, v = (1 - (m[1] * X + m[5] * Y + m[9] * Z + m[13]) / W) * h / 2 - y;
    const d = u * u + v * v + 40 * W / camera.far;
    if (d < least) {
      least = d;
      best = i;
    }
  }
  if (best < 0) {
    $('card').hidden = true;
    mark.geometry.setDrawRange(0, 0);
    return draw();
  }
  mark.geometry.dispose();
  const way = new Float32Array(3 * s.count[best]);
  for (let k = 0; k < s.count[best]; k++) way.set(place(s, s.first[best] + k), 3 * k);
  mark.geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(way, 3));
  card(s, best);
  draw();
}
function pickFlat(x, y) {
  const px = (x - flat.x) / flat.z, py = (y - flat.y) / flat.z;
  let least = (9 / flat.z) ** 2;
  flat.picked = null;
  for (const l of shown.on_flat) {
    if (shown.mm[l[0]] < 10 * $('least').value) continue;
    for (let k = 3; k < l.length; k += 2) {
      const ax = l[k - 2], ay = l[k - 1], dx = l[k] - ax, dy = l[k + 1] - ay;
      const u = Math.min(Math.max(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0), 1);
      const d = (ax + u * dx - px) ** 2 + (ay + u * dy - py) ** 2;
      if (d < least) {
        least = d;
        flat.picked = l;
      }
    }
  }
  flat.picked ? card(shown, flat.picked[0]) : $('card').hidden = true;
  draw();
}

function tell() {
  const s = shown, flatNow = state.view === 'flat', number = v => v.toLocaleString('en'), u = s.object.material.uniforms;
  $('three').hidden = flatNow;
  $('flat').hidden = !flatNow;
  document.querySelectorAll('.space').forEach(e => e.hidden = flatNow);
  document.querySelectorAll('.sheet').forEach(e => e.hidden = !flatNow);
  $('view-scroll').setAttribute('aria-pressed', !flatNow);
  $('view-flat').setAttribute('aria-pressed', flatNow);
  $('lines').setAttribute('aria-pressed', state.lines);
  $('legend').hidden = flatNow || $('colour').value !== '0';
  $('colour').options[0].text = flatNow ? 'line by line' : 'by turn';
  const mm = +$('least').value, n = howMany(s, mm);
  let metres = 0;
  for (let i = 0; i < n; i++) metres += s.mm[i] / 1e4;
  u.from.value = +$('from').value;
  u.to.value = +$('to').value;
  u.mode.value = +$('colour').value;
  [u.core.value, u.outside.value] = s.turns;
  s.object.geometry.setDrawRange(0, n ? s.last[n - 1] : 0);
  $('least-now').textContent = `${mm} mm`;
  $('turns-now').textContent = `${$('from').value} to ${$('to').value}`;
  $('tip').textContent = flatNow
    ? `Turn ${s.turn} of ${s.scroll}, laid flat. Drag, scroll or pinch. L takes the lines off.`
    : `${number(n)} lines, ${number(Math.round(metres))} m. Drag to turn it, scroll to come closer, click a line.`;
  history.replaceState(null, '', `#${state.key}${flatNow ? ',flat' : ''}`);
  draw();
}

async function picture() {
  const s = shown;
  if (flat.of === s.key) return;
  flat.of = s.key;
  flat.picture = null;
  let p;
  try {
    await again(q => {                  // a new address each time, Safari doesn't fetch the same one again
      p = new Image();
      p.src = `data/${s.key}_flat.webp?v=${VERSION}${q ? '.' + q : ''}`;
      return p.decode();
    });
  } catch (e) {
    if (shown !== s) return;
    flat.of = '';
    if (last === s.key && state.view === 'flat') $('tip').textContent = "The flat map didn't load. Press Flat again.";
    return;
  }
  if (shown !== s) return;
  flat.picture = p;
  draw();
}

let last = '';
async function show(key, view) {
  last = key;
  document.querySelectorAll('[data-scroll]').forEach(b => b.setAttribute('aria-pressed', b.dataset.scroll === key));
  $('tip').textContent = 'Loading the lines ..';
  const s = await load(key).catch(() => null);
  if (last !== key) return;        // another scroll was chosen meanwhile
  if (!s) {
    $('tip').textContent = "The lines didn't load. Choose the scroll again.";
    return;
  }
  if (shown) scene.remove(shown.object);
  shown = s;
  state.key = key;
  scene.add(build(s));
  mark.geometry.setDrawRange(0, 0);
  for (const [i, id] of ['from', 'to'].entries()) {
    [$(id).min, $(id).max] = s.turns;
    $(id).value = s.turns[i];
  }
  home(s);
  go(view || state.view);
}

document.querySelectorAll('[data-scroll]').forEach(b => b.onclick = () => show(b.dataset.scroll));
function go(view) {
  state.view = view;
  $('card').hidden = true;
  flat.picked = null;
  tell();
  if (view === 'flat') {
    fit();
    picture();
  }
}
$('view-scroll').onclick = () => go('scroll');
$('view-flat').onclick = () => go('flat');
$('lines').onclick = () => {
  state.lines = !state.lines;
  tell();
};
for (const id of ['least', 'from', 'to', 'colour']) $(id).oninput = () => {
  if (+$('from').value > +$('to').value) $(id === 'from' ? 'to' : 'from').value = $(id).value;
  tell();
};
for (const [button, panel] of [['about-open', 'about'], ['use-open', 'use'], ['start', 'use']]) {
  $(button).onclick = () => { $(panel).hidden = false; $('start').hidden = true; };
}
for (const b of document.querySelectorAll('.panel .close')) b.onclick = () => b.closest('.panel').hidden = true;
addEventListener('keydown', e => {
  if (e.key === 'Escape') $('about').hidden = $('use').hidden = true;
  if (e.key.toLowerCase() === 'l' && state.view === 'flat') $('lines').click();
});
addEventListener('resize', draw);

let down = null;
canvas.addEventListener('pointerdown', e => down = [e.offsetX, e.offsetY]);
canvas.addEventListener('pointerup', e => {
  if (down && Math.hypot(e.offsetX - down[0], e.offsetY - down[1]) < 4) pick(e.offsetX, e.offsetY);
});
const fingers = new Map(), sheet = $('flat');
let moved = 0;
sheet.addEventListener('pointerdown', e => {
  sheet.setPointerCapture(e.pointerId);
  if (!fingers.size) moved = 0;
  fingers.set(e.pointerId, [e.offsetX, e.offsetY]);
});
sheet.addEventListener('pointermove', e => {
  const was = fingers.get(e.pointerId);
  if (!was) return;
  const now = [e.offsetX, e.offsetY];
  if (fingers.size === 2) {
    const other = [...fingers].find(([id]) => id !== e.pointerId)[1];
    const f = Math.hypot(now[0] - other[0], now[1] - other[1]) / Math.max(Math.hypot(was[0] - other[0], was[1] - other[1]), 1);
    zoom((now[0] + other[0]) / 2, (now[1] + other[1]) / 2, f);
    moved = 99;
  } else {
    flat.x += now[0] - was[0];
    flat.y += now[1] - was[1];
    moved += Math.hypot(now[0] - was[0], now[1] - was[1]);
    draw();
  }
  fingers.set(e.pointerId, now);
});
for (const end of ['pointerup', 'pointercancel']) sheet.addEventListener(end, e => {
  if (fingers.size === 1 && moved < 4 && end === 'pointerup') pickFlat(e.offsetX, e.offsetY);
  fingers.delete(e.pointerId);
});
sheet.addEventListener('wheel', e => {
  e.preventDefault();
  zoom(e.offsetX, e.offsetY, Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016)));
}, {passive: false});

const [key, ...more] = location.hash.slice(1).split(',');
const first = [...document.querySelectorAll('[data-scroll]')].map(b => b.dataset.scroll);
show(first.includes(key) ? key : first[0], more.includes('flat') ? 'flat' : 'scroll');
