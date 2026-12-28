import * as THREE from 'three';
import {OrbitControls} from './OrbitControls.js';

const $ = id => document.getElementById(id);
const VERSION = 3;
const files = {}, state = {key: '', by: 'both', view: 'scroll', lines: true};
const tools = {mitos: {name: 'MITOS', end: '', sure: [.85, .97], colour: [.95, .76, .38]}, atlas: {name: 'atlas-fiber-2D', end: '_atlas', sure: [.5, .9], colour: [.36, .68, .97]}};
let shown = [], only = false;       // the sets on the screen, and whether a fibre that both have is shown once

// the lines of one scroll and one program: counts, chances and lengths by line, then the points
async function load(key, by) {
  const file = key + tools[by].end;
  if (files[file]) return files[file];
  const [head, body] = await Promise.all([fetch(`data/${file}.json?v=${VERSION}`), fetch(`data/${file}.bin.gz?v=${VERSION}`)]);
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
  s.picture = `data/${s.picture || file + '_flat.webp'}?v=${VERSION}`;
  s.tool = tools[by];
  const bits = s.kept ? atob(s.kept) : null;       // the lines that the set of both programs holds
  s.kept = Uint8Array.from({length: n}, (_, i) => bits ? bits.charCodeAt(i >> 3) >> (i & 7) & 1 : 1);
  s.before = new Uint32Array(n + 1);
  for (let i = 0; i < n; i++) s.before[i + 1] = s.before[i] + s.kept[i];
  return files[file] = s;
}
const seen = (s, i) => !only || s.kept[i];
const place = (s, p) => [0, 1, 2].map(a => s.lo[a] + s.xyz[3 * p + a] * s.step);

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
const look = s => new THREE.ShaderMaterial({
  uniforms: {
    from: {value: 0}, to: {value: 99}, core: {value: 0}, outside: {value: 99}, colours: {value: colours}, mode: {value: 0}, only: {value: 0},
    low: {value: s.tool.sure[0]}, high: {value: s.tool.sure[1]}, own: {value: new THREE.Vector3(...s.tool.colour)}, near: {value: 0}, far: {value: 1}
  },
  vertexShader: `
    attribute float turn, sure, len, kept;
    uniform float core, outside, low, high, near, far, only;
    uniform int mode;
    uniform vec3 own;
    uniform sampler2D colours;
    varying vec3 colour;
    varying float t, fade;
    void main() {
      t = kept < only ? -9. : turn;
      colour = mode == 0 ? texture2D(colours, vec2((turn - core) / max(outside - core, 1.) * .996 + .002, .5)).rgb
        : mode == 1 ? mix(vec3(.85, .32, .2), vec3(.45, .85, .6), smoothstep(low, high, sure)) : mode == 3 ? own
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
  const n = s.points, g = new THREE.BufferGeometry(), pos = new Float32Array(3 * n);
  const sure = new Float32Array(n), len = new Float32Array(n), kept = new Float32Array(n);
  for (let p = 0; p < 3 * n; p++) pos[p] = s.lo[p % 3] + s.xyz[p] * s.step;
  const index = new Uint32Array(2 * (n - s.lines));
  let k = 0;
  s.last = new Uint32Array(s.lines);
  for (let i = 0; i < s.lines; i++) {
    for (let p = s.first[i]; p < s.first[i + 1]; p++) {
      sure[p] = s.mean[i] / 200;
      len[p] = s.mm[i] / 10;
      kept[p] = s.kept[i];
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
  g.setAttribute('kept', new THREE.BufferAttribute(kept, 1));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.computeBoundingSphere();
  s.pos = pos;
  s.object = new THREE.LineSegments(g, look(s));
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
    if (!shown.length) return;
    gl.setPixelRatio(r);
    gl.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    const ball = shown[0].object.geometry.boundingSphere, d = camera.position.distanceTo(ball.center);
    for (const s of shown) {
      s.object.material.uniforms.near.value = Math.max(d - ball.radius, 0);
      s.object.material.uniforms.far.value = d + ball.radius;
    }
    gl.render(scene, camera);
  });
}

function home(s) {
  const b = s.object.geometry.boundingSphere, wide = canvas.clientWidth / canvas.clientHeight;
  turnIt.target.copy(b.center);
  camera.position.copy(b.center).add(new THREE.Vector3(.8, -1.9, -1.6).normalize().multiplyScalar(b.radius * (wide < 1 ? 5.4 : 3.35)));
  camera.near = b.radius / 200;
  camera.far = b.radius * 20;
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
  return mode === '1' ? mix([.85, .32, .2], [.45, .85, .6], smooth(...s.tool.sure, s.mean[i] / 200))
    : mode === '2' ? mix([.45, .55, .8], [1, .82, .42], smooth(8, 60, s.mm[i] / 10))
    : mode === '3' ? mix(s.tool.colour, s.tool.colour, 0) : `hsl(${(i * 137.5) % 360} 85% 62%)`;
}
function drawFlat(w, h, r) {
  const c = $('flat'), g = flat.ctx;
  c.width = w * r;
  c.height = h * r;
  g.setTransform(r, 0, 0, r, 0, 0);
  g.fillStyle = '#0e0e0e';
  g.fillRect(0, 0, w, h);
  if (!shown.length || !flat.picture) return;
  g.setTransform(r * flat.z, 0, 0, r * flat.z, r * flat.x, r * flat.y);
  g.imageSmoothingEnabled = flat.z < 3;
  g.drawImage(flat.picture, 0, 0);
  if (!state.lines) return;
  g.lineWidth = Math.max(1.5 / flat.z, .8);
  for (const s of shown) for (const l of s.on_flat) {
    if (s.mm[l[0]] < 10 * $('least').value || !seen(s, l[0])) continue;
    g.strokeStyle = l === flat.picked ? '#fff' : paint(s, l[0]);
    g.beginPath();
    for (let k = 1; k < l.length; k += 2) k === 1 ? g.moveTo(l[1], l[2]) : g.lineTo(l[k], l[k + 1]);
    g.stroke();
  }
}
function fit() {
  const c = $('flat'), [w, h] = shown[0].flat, W = c.clientWidth;
  const top = W < 1100 ? $('by').offsetHeight + 24 : 0, H = c.clientHeight - top - (W < 1100 ? $('tip').offsetHeight + 24 : 0);
  flat.z = Math.min(W / w, H / h) * .96;
  flat.x = (W - w * flat.z) / 2;
  flat.y = top + (H - h * flat.z) / 2;
}
function zoom(x, y, f) {
  const z = Math.min(Math.max(flat.z * f, .05), 12);
  flat.x = x - (x - flat.x) * z / flat.z;
  flat.y = y - (y - flat.y) * z / flat.z;
  flat.z = z;
  draw();
}

function card(s, i) {
  const p = s.first[i], q = s.first[i + 1] - 1, a = place(s, p), b = place(s, q);
  const zyx = v => v.slice().reverse().map(Math.round).join(' ');
  const t = [s.turn[p], s.turn[q]], mean = (s.mean[i] / 200).toFixed(2);
  const sure = s.tool === tools.atlas ? `score ${mean}, by atlas-fiber-2D` : `mean chance ${mean}, lowest ${(s.low[i] / 200).toFixed(2)}, by MITOS`;
  $('card').innerHTML = `<b>${s.scroll}, turn ${t[0]}${t[1] !== t[0] ? ' to ' + t[1] : ''}</b>${(s.mm[i] / 10).toFixed(1)} mm, ${sure}<br>from z y x <code>${zyx(a)}</code><br>to z y x <code>${zyx(b)}</code><br><code>${s.scroll.replace('. ', s.scroll.length < 11 ? '0' : '')}_${s.names[i]}</code>`;
  $('card').hidden = false;
}

// a click takes the nearest line on the screen
function pick(x, y) {
  const c = canvas, w = c.clientWidth, h = c.clientHeight;
  const m = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).elements;
  const from = +$('from').value, to = +$('to').value;
  let best = null, least = 81;
  for (const s of shown) for (let i = 0, n = howMany(s, $('least').value); i < n; i++) {
    if (!seen(s, i)) continue;
    for (let p = s.first[i]; p < s.first[i + 1]; p++) {
      if (s.turn[p] < from || s.turn[p] > to) continue;
      const X = s.pos[3 * p], Y = s.pos[3 * p + 1], Z = s.pos[3 * p + 2], W = m[3] * X + m[7] * Y + m[11] * Z + m[15];
      const u = ((m[0] * X + m[4] * Y + m[8] * Z + m[12]) / W + 1) * w / 2 - x, v = (1 - (m[1] * X + m[5] * Y + m[9] * Z + m[13]) / W) * h / 2 - y;
      const d = u * u + v * v + 40 * W / camera.far;
      if (d < least) {
        least = d;
        best = [s, i];
      }
    }
  }
  if (!best) {
    $('card').hidden = true;
    mark.geometry.setDrawRange(0, 0);
    return draw();
  }
  mark.geometry.dispose();
  const [s, i] = best;
  mark.geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(s.pos.slice(3 * s.first[i], 3 * s.first[i + 1]), 3));
  card(s, i);
  draw();
}
function pickFlat(x, y) {
  const px = (x - flat.x) / flat.z, py = (y - flat.y) / flat.z;
  let least = (9 / flat.z) ** 2;
  flat.picked = null;
  let from = null;
  for (const s of shown) for (const l of s.on_flat) {
    if (s.mm[l[0]] < 10 * $('least').value || !seen(s, l[0])) continue;
    for (let k = 3; k < l.length; k += 2) {
      const ax = l[k - 2], ay = l[k - 1], dx = l[k] - ax, dy = l[k + 1] - ay;
      const u = Math.min(Math.max(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0), 1);
      const d = (ax + u * dx - px) ** 2 + (ay + u * dy - py) ** 2;
      if (d < least) {
        least = d;
        flat.picked = l;
        from = s;
      }
    }
  }
  flat.picked ? card(from, flat.picked[0]) : $('card').hidden = true;
  draw();
}

function tell() {
  const s = shown[0], flatNow = state.view === 'flat', number = v => v.toLocaleString('en');
  $('three').hidden = flatNow;
  $('flat').hidden = !flatNow;
  document.querySelectorAll('.space').forEach(e => e.hidden = flatNow);
  document.querySelectorAll('.sheet').forEach(e => e.hidden = !flatNow);
  $('view-scroll').setAttribute('aria-pressed', !flatNow);
  $('view-flat').setAttribute('aria-pressed', flatNow);
  $('lines').setAttribute('aria-pressed', state.lines);
  $('legend').hidden = flatNow || $('colour').value !== '0';
  $('nets').hidden = $('colour').value !== '3';
  $('colour').options[0].text = flatNow ? 'line by line' : 'by turn';
  const mm = +$('least').value;
  let n = 0, all = 0, metres = 0;
  for (const s of shown) {
    const m = howMany(s, mm), u = s.object.material.uniforms;
    n += only ? s.before[m] : m;
    all += only ? s.before[s.lines] : s.lines;
    for (let i = 0; i < s.lines; i++) if (seen(s, i)) metres += s.mm[i] / 1e4;
    u.from.value = +$('from').value;
    u.to.value = +$('to').value;
    u.mode.value = +$('colour').value;
    u.only.value = only ? 1 : 0;
    [u.core.value, u.outside.value] = s.turns;
    s.object.geometry.setDrawRange(0, m ? s.last[m - 1] : 0);
  }
  $('least-now').textContent = `${mm} mm`;
  $('turns-now').textContent = `${$('from').value} to ${$('to').value}`;
  $('tip').textContent = flatNow
    ? `Turn ${s.flat_turn} of ${s.scroll}, laid flat. Drag, scroll or pinch. L takes the lines off.`
    : `${number(n)} of ${number(all)} lines, ${metres.toFixed(1)} m in all. Drag to turn it, scroll to come closer, click a line.`;
  history.replaceState(null, '', `#${state.key}${flatNow ? ',flat' : ''}${state.by === 'both' ? '' : ',' + state.by}`);
  draw();
}

async function show(key, view, by = state.by) {
  const again = key === state.key, two = $('by').dataset.two.includes(key);
  if (!two) by = 'mitos';
  $('tip').textContent = 'Loading the lines ..';
  const sets = await Promise.all((by === 'both' ? ['mitos', 'atlas'] : [by]).map(b => load(key, b)));
  for (const s of shown) scene.remove(s.object);
  shown = sets;
  only = by === 'both';
  state.key = key;
  state.by = by;
  state.view = view || state.view;
  for (const s of sets) scene.add(build(s));
  mark.geometry.setDrawRange(0, 0);
  $('card').hidden = true;
  flat.picked = null;
  const turns = [Math.min(...sets.map(s => s.turns[0])), Math.max(...sets.map(s => s.turns[1]))];
  for (const [i, id] of ['from', 'to'].entries()) {        // a slider that stood at its end goes to the new end
    const e = $(id), now = e.value, end = !again || now === (i ? e.max : e.min);
    [e.min, e.max] = turns;
    e.value = end ? turns[i] : now;
  }
  document.querySelectorAll('[data-scroll]').forEach(b => b.setAttribute('aria-pressed', b.dataset.scroll === key));
  document.querySelectorAll('[data-by]').forEach(b => {
    b.setAttribute('aria-pressed', b.dataset.by === by);
    b.disabled = !two && b.dataset.by !== 'mitos';
  });
  if (!again) {
    home(sets[0]);
    flat.picture = null;
  }
  tell();
  const file = sets[0].picture;
  if (flat.picture && flat.picture.name === file) return;
  const picture = new Image();
  picture.src = picture.name = file;
  await picture.decode();
  if (shown[0].picture !== file) return;
  if (!flat.picture) fit();
  flat.picture = picture;
  draw();
}

document.querySelectorAll('[data-scroll]').forEach(b => b.onclick = () => show(b.dataset.scroll));
document.querySelectorAll('[data-by]').forEach(b => b.onclick = () => show(state.key, state.view, b.dataset.by));
function go(view) {
  state.view = view;
  $('card').hidden = true;
  flat.picked = null;
  tell();
  if (view === 'flat') fit();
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

const [key, ...more] = location.hash.slice(1).split(',');
const first = [...document.querySelectorAll('[data-scroll]')].map(b => b.dataset.scroll);
show(first.includes(key) ? key : first[0], more.includes('flat') ? 'flat' : 'scroll', ['mitos', 'atlas'].find(b => more.includes(b)) || 'both');
