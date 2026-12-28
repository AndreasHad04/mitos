import * as THREE from 'three';
import {OrbitControls} from './OrbitControls.js';

const $ = id => document.getElementById(id);
const scrolls = {}, state = {key: '', view: 'scroll', lines: true};
let shown = null;

// the lines of one scroll: counts, chances and lengths by line, then the points
async function load(key) {
  if (scrolls[key]) return scrolls[key];
  const [head, body] = await Promise.all([fetch(`data/${key}.json`), fetch(`data/${key}.bin.gz`)]);
  const s = await head.json();
  const raw = await new Response(body.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const n = s.lines;
  s.flat_turn = s.turn;
  let at = 0;
  s.count = new Uint16Array(raw, 0, n);
  at = 2 * n;
  s.low = new Uint8Array(raw, at, n);
  s.mean = new Uint8Array(raw, at + n, n);
  s.mm = new Uint16Array(raw, at + 2 * n, n);
  at += 4 * n;
  s.xyz = new Uint16Array(raw, at, 3 * s.points);
  s.turn = new Uint8Array(raw, at + 6 * s.points, s.points);
  s.first = new Uint32Array(n + 1);
  for (let i = 0; i < n; i++) s.first[i + 1] = s.first[i] + s.count[i];
  return scrolls[key] = s;
}
const place = (s, p) => [0, 1, 2].map(a => s.lo[a] + s.xyz[3 * p + a] * s.step);

// the scroll in space
const canvas = $('three');
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(35, 1, 100, 1e6);
camera.up.set(0, 0, -1);
const gl = new THREE.WebGLRenderer({canvas, antialias: true, preserveDrawingBuffer: true});
gl.setClearColor(0x0e0e0e);
const turnIt = new OrbitControls(camera, canvas);
turnIt.addEventListener('change', draw);
const look = new THREE.ShaderMaterial({
  uniforms: {from: {value: 0}, to: {value: 99}, many: {value: 60}, mode: {value: 0}, near: {value: 0}, far: {value: 1}},
  vertexShader: `
    attribute float turn, sure, len;
    uniform float many, near, far;
    uniform int mode;
    varying vec3 colour;
    varying float t, fade;
    vec3 wheel(float a) { return .56 + .42 * cos(6.28318 * (a + vec3(0., .36, .68))); }
    void main() {
      t = turn;
      colour = mode == 0 ? wheel(turn * .0831) : mode == 1 ? mix(vec3(.85, .32, .2), vec3(.45, .85, .6), smoothstep(.85, .97, sure))
        : mix(vec3(.32, .36, .45), vec3(1., .82, .42), smoothstep(8., 60., len));
      vec4 p = modelViewMatrix * vec4(position, 1.);
      fade = 1. - .72 * clamp((-p.z - near) / (far - near), 0., 1.);
      gl_Position = projectionMatrix * p;
    }`,
  fragmentShader: `
    uniform float from, to;
    varying vec3 colour;
    varying float t, fade;
    void main() {
      if (t < from - .5 || t > to + .5) discard;
      gl_FragColor = vec4(colour * fade, 1.);
    }`
});
const mark = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({color: 0xffffff, depthTest: false}));
mark.frustumCulled = false;
scene.add(mark);

function build(s) {
  if (s.object) return s.object;
  const n = s.points, g = new THREE.BufferGeometry(), pos = new Float32Array(3 * n), sure = new Float32Array(n), len = new Float32Array(n);
  for (let p = 0; p < 3 * n; p++) pos[p] = s.lo[p % 3] + s.xyz[p] * s.step;
  const index = new Uint32Array(2 * (n - s.lines));
  let k = 0;
  s.last = new Uint32Array(s.lines);
  for (let i = 0; i < s.lines; i++) {
    for (let p = s.first[i]; p < s.first[i + 1]; p++) {
      sure[p] = s.mean[i] / 200;
      len[p] = s.mm[i] / 10;
      if (p + 1 < s.first[i + 1]) {
        index[k++] = p;
        index[k++] = p + 1;
      }
    }
    s.last[i] = k;
  }
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('turn', new THREE.BufferAttribute(Float32Array.from(s.turn), 1));
  g.setAttribute('sure', new THREE.BufferAttribute(sure, 1));
  g.setAttribute('len', new THREE.BufferAttribute(len, 1));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.computeBoundingSphere();
  s.pos = pos;
  s.object = new THREE.LineSegments(g, look);
  s.object.frustumCulled = false;
  return s.object;
}

// lines are sorted by length, so the shortest ones are left out by drawing fewer
function howMany(s, mm) {
  let a = 0, b = s.lines;
  while (a < b) {
    const m = (a + b) >> 1;
    if (s.mm[m] >= mm * 10) a = m + 1; else b = m;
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
    const ball = shown.object.geometry.boundingSphere, d = camera.position.distanceTo(ball.center);
    look.uniforms.near.value = Math.max(d - ball.radius, 0);
    look.uniforms.far.value = d + ball.radius;
    gl.render(scene, camera);
  });
}

function home(s) {
  const b = s.object.geometry.boundingSphere, wide = canvas.clientWidth / canvas.clientHeight;
  turnIt.target.copy(b.center);
  camera.position.copy(b.center).add(new THREE.Vector3(.86, -2.3, -.95).normalize().multiplyScalar(b.radius * (wide < 1 ? 5.4 : 3.35)));
  camera.near = b.radius / 200;
  camera.far = b.radius * 20;
  turnIt.update();
}

// a turn laid flat
const flat = {x: 0, y: 0, z: 1, picture: null, ctx: $('flat').getContext('2d')};
const hue = i => `hsl(${(i * 137.5) % 360} 85% 62%)`;
function drawFlat(w, h, r) {
  const c = $('flat'), g = flat.ctx, s = shown;
  c.width = w * r;
  c.height = h * r;
  g.setTransform(r, 0, 0, r, 0, 0);
  g.fillStyle = '#0e0e0e';
  g.fillRect(0, 0, w, h);
  if (!s || !flat.picture) return;
  g.setTransform(r * flat.z, 0, 0, r * flat.z, r * flat.x, r * flat.y);
  g.imageSmoothingEnabled = flat.z < 3;
  g.drawImage(flat.picture, 0, 0);
  if (!state.lines) return;
  g.lineWidth = Math.max(1.5 / flat.z, .8);
  for (const l of s.on_flat) {
    if (s.mm[l[0]] < 10 * $('least').value) continue;
    g.strokeStyle = l === flat.picked ? '#fff' : hue(l[0]);
    g.beginPath();
    for (let k = 1; k < l.length; k += 2) k === 1 ? g.moveTo(l[1], l[2]) : g.lineTo(l[k], l[k + 1]);
    g.stroke();
  }
}
function fit() {
  const c = $('flat'), [w, h] = shown.flat;
  flat.z = Math.min(c.clientWidth / w, c.clientHeight / h) * .96;
  flat.x = (c.clientWidth - w * flat.z) / 2;
  flat.y = (c.clientHeight - h * flat.z) / 2;
}
function zoom(x, y, f) {
  const z = Math.min(Math.max(flat.z * f, .05), 12);
  flat.x = x - (x - flat.x) * z / flat.z;
  flat.y = y - (y - flat.y) * z / flat.z;
  flat.z = z;
  draw();
}

function card(i) {
  const s = shown, p = s.first[i], q = s.first[i + 1] - 1, a = place(s, p), b = place(s, q);
  const zyx = v => v.slice().reverse().map(Math.round).join(' ');
  const t = [s.turn[p], s.turn[q]];
  $('card').innerHTML = `<b>${s.scroll}, turn ${t[0]}${t[1] !== t[0] ? ' to ' + t[1] : ''}</b>${(s.mm[i] / 10).toFixed(1)} mm, mean chance ${(s.mean[i] / 200).toFixed(2)}, lowest ${(s.low[i] / 200).toFixed(2)}<br>from z y x <code>${zyx(a)}</code><br>to z y x <code>${zyx(b)}</code><br><code>${s.scroll.replace('. ', s.scroll.length < 11 ? '0' : '')}_${s.names[i]}</code>`;
  $('card').hidden = false;
}

// a click takes the nearest line on the screen
function pick(x, y) {
  const s = shown, c = canvas, w = c.clientWidth, h = c.clientHeight;
  const m = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements;
  const n = howMany(s, $('least').value), from = +$('from').value, to = +$('to').value;
  let best = -1, least = 81;
  for (let i = 0; i < n; i++) {
    for (let p = s.first[i]; p < s.first[i + 1]; p++) {
      if (s.turn[p] < from || s.turn[p] > to) continue;
      const X = s.pos[3 * p], Y = s.pos[3 * p + 1], Z = s.pos[3 * p + 2], W = m[3] * X + m[7] * Y + m[11] * Z + m[15];
      const u = ((m[0] * X + m[4] * Y + m[8] * Z + m[12]) / W + 1) * w / 2 - x, v = (1 - (m[1] * X + m[5] * Y + m[9] * Z + m[13]) / W) * h / 2 - y;
      const d = u * u + v * v + 40 * W / camera.far;
      if (d < least) {
        least = d;
        best = i;
      }
    }
  }
  if (best < 0) {
    $('card').hidden = true;
    mark.geometry.setDrawRange(0, 0);
    return draw();
  }
  mark.geometry.dispose();
  mark.geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(s.pos.slice(3 * s.first[best], 3 * s.first[best + 1]), 3));
  card(best);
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
  flat.picked ? card(flat.picked[0]) : $('card').hidden = true;
  draw();
}

function tell() {
  const s = shown, flatNow = state.view === 'flat';
  $('three').hidden = flatNow;
  $('flat').hidden = !flatNow;
  document.querySelectorAll('.space').forEach(e => e.hidden = flatNow);
  document.querySelectorAll('.sheet').forEach(e => e.hidden = !flatNow);
  $('view-scroll').setAttribute('aria-pressed', !flatNow);
  $('view-flat').setAttribute('aria-pressed', flatNow);
  $('lines').setAttribute('aria-pressed', state.lines);
  const mm = +$('least').value, n = howMany(s, mm);
  $('least-now').textContent = `${mm} mm`;
  $('turns-now').textContent = `${$('from').value} to ${$('to').value}`;
  $('tip').textContent = flatNow
    ? `Turn ${s.flat_turn} of ${s.scroll}, laid flat. Drag, scroll or pinch. L takes the lines off.`
    : `${n.toLocaleString('en')} of ${s.lines.toLocaleString('en')} lines, ${s.metres} m in all. Drag to turn it, scroll to come closer, click a line.`;
  look.uniforms.from.value = +$('from').value;
  look.uniforms.to.value = +$('to').value;
  look.uniforms.mode.value = +$('colour').value;
  s.object.geometry.setDrawRange(0, n ? s.last[n - 1] : 0);
  history.replaceState(null, '', `#${state.key}${flatNow ? ',flat' : ''}`);
  draw();
}

async function show(key, view) {
  $('tip').textContent = 'Loading the lines ..';
  const s = await load(key);
  if (shown) scene.remove(shown.object);
  shown = s;
  state.key = key;
  state.view = view || state.view;
  scene.add(build(s));
  mark.geometry.setDrawRange(0, 0);
  $('card').hidden = true;
  flat.picked = null;
  for (const id of ['from', 'to']) {
    $(id).min = s.turns[0];
    $(id).max = s.turns[1];
    $(id).value = id === 'from' ? s.turns[0] : s.turns[1];
  }
  document.querySelectorAll('[data-scroll]').forEach(b => b.setAttribute('aria-pressed', b.dataset.scroll === key));
  home(s);
  tell();
  const picture = new Image();
  picture.src = `data/${key}_flat.webp`;
  await picture.decode();
  if (shown !== s) return;
  flat.picture = picture;
  fit();
  draw();
}

document.querySelectorAll('[data-scroll]').forEach(b => b.onclick = () => show(b.dataset.scroll));
$('view-scroll').onclick = () => { state.view = 'scroll'; tell(); };
$('view-flat').onclick = () => { state.view = 'flat'; tell(); fit(); draw(); };
$('lines').onclick = () => { state.lines = !state.lines; tell(); };
for (const id of ['least', 'from', 'to', 'colour']) $(id).oninput = () => {
  if (+$('from').value > +$('to').value) $(id === 'from' ? 'to' : 'from').value = $(id).value;
  tell();
};
$('about-open').onclick = () => $('about').hidden = false;
$('about-close').onclick = () => $('about').hidden = true;
addEventListener('keydown', e => {
  if (e.key === 'Escape') $('about').hidden = true;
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

const [key, view] = location.hash.slice(1).split(',');
const first = [...document.querySelectorAll('[data-scroll]')].map(b => b.dataset.scroll);
show(first.includes(key) ? key : first[0], view === 'flat' ? 'flat' : 'scroll');
