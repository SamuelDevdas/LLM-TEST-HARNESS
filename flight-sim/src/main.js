import './style.css';
import * as THREE from 'three';
import { createSky, createLights, createTerrain, createSea, createClouds, updateWorld, terrainHeight, applyMood } from './world.js';
import { createJet, updateJet } from './jet.js';
import { createFlight, updateFlight } from './flight.js';
import { createCourse, updateCourse, resetCourse } from './course.js';
import { createInput } from './input.js';
import { createStorm } from './storm.js';
import { createUI } from './ui.js';
import * as audio from './audio.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const app = document.getElementById('app');
const ui = createUI(app);
const input = createInput();

// ---------- renderer ----------
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.18;
app.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.5, 20000);
camera.position.set(2400, 260, 0);
const fillLight = new THREE.DirectionalLight('#e8ecff', 0.45);
scene.add(fillLight, fillLight.target);

const sky = createSky(scene);
const lights = createLights(scene);
const terrain = createTerrain(scene);
const sea = createSea(scene);
const clouds = createClouds(scene);
const jet = createJet(scene);
const flight = createFlight(jet.group);
let course = createCourse(scene);

// rain overlay (storm mood): animated diagonal streaks
const rainEl = document.createElement('div');
rainEl.id = 'rain';
app.appendChild(rainEl);

// lightning flash layer (white, short) + storm system (strikes only while mood=storm)
const boltEl = document.createElement('div');
boltEl.id = 'boltflash';
app.appendChild(boltEl);
let stormActive = false;
const storm = createStorm(scene, camera, (dist) => audio.thunder(dist));
const moodRefs = { sky, sea, sun: lights.sun, amb: lights.amb, fill: fillLight, clouds, scene, rainEl };
ui.onPick((k, v) => {
  if (k === 'course') {
    scene.remove(course.group);
    // dispose the old course: fresh TorusGeometry + 12 cloned materials per build
    course.group.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
    course = createCourse(scene, v);
    if (window.__skyline) window.__skyline.course = course;
  } else {
    applyMood(v, moodRefs);
    const wasStorm = stormActive;
    stormActive = v === 'storm';
    if (wasStorm && !stormActive) storm.reset(); // never leave a frozen bolt in a clear sky
  }
});

// bloom chain: sun, sun glitter, neon rings and engine glow bloom; everything below
// the threshold stays crisp (no overall haze)
const composer = new EffectComposer(renderer);
composer.setPixelRatio(Math.min(devicePixelRatio, 2));
composer.setSize(innerWidth, innerHeight);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.55, 0.65, 0.82);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------- camera ----------
const camTarget = new THREE.Vector3();
function updateCamera(dt) {
  const ch = Math.cos(flight.heading), sh = Math.sin(flight.heading);
  const cp = Math.cos(flight.pitch), sp = Math.sin(flight.pitch);
  const fwd = new THREE.Vector3(-sh * cp, sp, -ch * cp);
  // chase rig: sit high and behind, aim down the flight path (lead point) so the
  // horizon and the next gate stay in frame instead of the jet's tail
  const desired = flight.pos.clone().addScaledVector(fwd, -16).add(new THREE.Vector3(0, 6.5, 0));
  camera.position.lerp(desired, Math.min(1, dt * 3.2));
  camTarget.copy(flight.pos).addScaledVector(fwd, 26).add(new THREE.Vector3(0, 2, 0));
  camera.lookAt(camTarget);
  camera.rotation.z += -flight.roll * 0.35; // subtle bank
  // FOV as a pure function of speed (PerDia SpeedFx3 pattern): the world rushes
  // out past the edges at speed; exponential ease keeps the feel frame-rate independent
  const speedK = Math.min(1, Math.max(0, (flight.speed - 62) / 43));
  const targetFov = 62 + speedK * 9 + flight.boost * 5;
  camera.fov += (targetFov - camera.fov) * (1 - Math.exp(-4 * dt));
  camera.updateProjectionMatrix();
  fillLight.position.copy(camera.position);
  fillLight.target.position.copy(camTarget);
}

// ---------- game state ----------
let running = false;
let startTime = 0;
let score = 0;
let combo = 0;
let lastGateTime = 0;

function beginFlight() {
  audio.startAudio();
  resetFlightSafe();
  running = true;
  startTime = performance.now();
  score = 0; combo = 0; lastGateTime = -99; // -99: a fast restart must not inherit the old run's combo window
  shake = 0; bloomPulse = 0;
  ui.showStart(false);
  ui.showFinish(false);
  ui.hud.classList.add('on');
}

function resetFlightSafe() {
  flight.pos.set(0, 260, 1500);
  // face the first gate: heading h gives forward (-sin h, 0, -cos h)
  const g0 = course.gates[0].pos;
  flight.heading = Math.atan2(-(g0.x - flight.pos.x), -(g0.z - flight.pos.z));
  flight.pitch = 0; flight.roll = 0; flight.speed = 62; flight.boost = 0;
  jet.group.position.copy(flight.pos);
  resetCourse(course);
}

function finishGame() {
  running = false;
  const secs = (performance.now() - startTime) / 1000;
  audio.finishFanfare();
  ui.showFinish(true, {
    time: `${Math.floor(secs / 60)}:${String(Math.floor(secs % 60)).padStart(2, '0')}`,
    score,
    gates: `${course.index}/${course.gates.length}`,
    title: 'CLEARED',
  });
}

ui.onStart(beginFlight);
ui.onAgain(beginFlight);
window.addEventListener('msrf-mute', () => { const m = audio.toggleMute(); ui.toast(m ? 'SOUND OFF' : 'SOUND ON'); });

// ---------- loop ----------
// gate-collect particle burst: additive sprites flung out of the ring, fading fast
const burstTex = (() => {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, 'rgba(255,255,255,1)');
  grd.addColorStop(0.4, 'rgba(255,220,170,0.6)');
  grd.addColorStop(1, 'rgba(255,200,140,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
})();
const bursts = [];
function gateBurst(pos) {
  for (let i = 0; i < 26; i++) {
    const m = new THREE.SpriteMaterial({ map: burstTex, color: '#ffd9a0', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const s = new THREE.Sprite(m);
    s.position.copy(pos);
    s.scale.setScalar(2.2 + Math.random() * 2.5);
    const th = Math.random() * Math.PI * 2, ph = Math.acos(2 * Math.random() - 1);
    s.userData.vel = new THREE.Vector3(Math.sin(ph) * Math.cos(th), Math.cos(ph), Math.sin(ph) * Math.sin(th)).multiplyScalar(14 + Math.random() * 22);
    s.userData.life = 0.7;
    scene.add(s);
    bursts.push(s);
  }
}
function updateBursts(dt) {
  for (let i = bursts.length - 1; i >= 0; i--) {
    const s = bursts[i];
    s.userData.life -= dt;
    if (s.userData.life <= 0) {
      scene.remove(s); s.material.dispose(); bursts.splice(i, 1); continue;
    }
    s.position.addScaledVector(s.userData.vel, dt);
    s.userData.vel.multiplyScalar(1 - dt * 2.2);
    s.material.opacity = Math.max(0, s.userData.life / 0.7);
  }
}

// boost speed-streak overlay (radial rays, masked away from screen center)
const streaksEl = document.createElement('div');
streaksEl.id = 'streaks';
app.appendChild(streaksEl);

// cinematic vignette + collect flash layers
const vignetteEl = document.createElement('div');
vignetteEl.id = 'vignette';
app.appendChild(vignetteEl);
const flashEl = document.createElement('div');
flashEl.id = 'flash';
app.appendChild(flashEl);
let flashTimer = 0;
function flash() {
  flashEl.classList.add('on');
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => flashEl.classList.remove('on'), 60);
}

// camera shake: impulse on gate collect, plus a low rumble while boosting
let shake = 0;

// bloom pulse: collect spikes bloom strength so the world flashes with the ring
let bloomPulse = 0;

// drifting ember particles: parallax depth around the camera while flying
const embers = [];
for (let i = 0; i < 34; i++) {
  const m = new THREE.SpriteMaterial({ map: burstTex, color: '#ffd9a0', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending });
  const s = new THREE.Sprite(m);
  s.scale.setScalar(0.5 + Math.random() * 0.9);
  s.position.set((Math.random() - 0.5) * 60, (Math.random() - 0.5) * 30, (Math.random() - 0.5) * 60);
  s.userData.drift = new THREE.Vector3((Math.random() - 0.5) * 1.2, 0.3 + Math.random() * 0.8, (Math.random() - 0.5) * 1.2);
  scene.add(s);
  embers.push(s);
}
function updateEmbers(dt) {
  for (const s of embers) {
    if (!running) { s.material.opacity = Math.max(0, s.material.opacity - dt * 2); continue; }
    s.material.opacity = Math.min(0.5, s.material.opacity + dt);
    s.position.addScaledVector(s.userData.drift, dt);
    // wrap around the camera so the cloud never depletes
    for (const ax of ['x', 'y', 'z']) {
      if (Math.abs(s.position[ax] - camera.position[ax]) > 30) s.position[ax] = camera.position[ax] + (Math.random() - 0.5) * 40;
    }
  }
}

// next-gate guide arrow (screen space): shows only when the gate is off-frame or behind
const guideEl = document.createElement('div');
guideEl.id = 'guide';
guideEl.innerHTML = '<svg width="26" height="26" viewBox="0 0 26 26"><path d="M13 2 L24 24 L13 18 L2 24 Z" fill="#ffc46a"/></svg>';
app.appendChild(guideEl);
const _gv = new THREE.Vector3();
function updateGuide() {
  const g = course.gates[course.index];
  if (!g || !running) { guideEl.style.display = 'none'; return; }
  _gv.copy(g.pos).project(camera);
  const w = innerWidth, h = innerHeight;
  const sx = (_gv.x * 0.5 + 0.5) * w, sy = (-_gv.y * 0.5 + 0.5) * h;
  const behind = _gv.z > 1;
  const dx = sx - w / 2, dy = sy - h / 2;
  const near = Math.hypot(dx, dy) < h * 0.22 && !behind;
  if (near) { guideEl.style.display = 'none'; return; }
  // park the arrow on an ellipse at ~38% of viewport height, rotated along the direction
  const a = Math.atan2(dy, dx);
  const rx = Math.min(w * 0.42, h * 0.62), ry = h * 0.38;
  const px = w / 2 + Math.cos(a) * rx, py = h / 2 + Math.sin(a) * ry;
  guideEl.style.display = 'block';
  guideEl.style.transform = `translate(${px}px, ${py}px) rotate(${a + Math.PI / 2}rad)`;
}

const clock = new THREE.Clock();
let time = 0;
function loop() {
  requestAnimationFrame(loop);
  const dt = Math.min(clock.getDelta(), 0.05);
  time += dt;
  input.sample();

  if (running) {
    updateFlight(flight, input.state, dt, time);
    const gate = updateCourse(course, flight.pos, time);
    if (gate) {
      combo = (time - lastGateTime < 8) ? combo + 1 : 0;
      lastGateTime = time;
      score += 100 + combo * 25;
      audio.chime();
      gateBurst(gate.pos);
      flash();
      shake = Math.min(1, shake + 0.55);
      bloomPulse = 0.5;
      ui.setGates(course.index, course.gates.length);
      ui.toast(combo > 0 ? `GATE ${course.index}/12 · COMBO +${combo * 25}` : `GATE ${course.index}/12`);
      if (course.index >= course.gates.length) finishGame();
    }
    updateCamera(dt);
    updateAudioTick();
    ui.setSpeed(Math.round(flight.speed * 3));
    ui.setAlt(Math.round(flight.pos.y * 3));
    ui.setGates(course.index, course.gates.length);
    ui.setTime((performance.now() - startTime) / 1000);
    ui.setScore(score);
    ui.setBoost(flight.boost);
    // shake: collect impulse + boost rumble, applied after lookAt so the aim stays true
    shake = Math.max(flight.boost * 0.28, shake - dt * 1.6);
    if (shake > 0.01) {
      camera.position.x += (Math.random() - 0.5) * shake * 1.6;
      camera.position.y += (Math.random() - 0.5) * shake * 1.6;
    }
    streaksEl.style.opacity = String(Math.max(0, flight.boost - 0.25) * 0.9);
    updateGuide();
  } else {
    streaksEl.style.opacity = '0';
    guideEl.style.display = 'none';
    audio.engineIdle(); // no humming under the finish card / menu
    // solar-side orbit: sunlit faces + glitter path on the water, never the shadow side
    const a = -2.16 + time * 0.02;
    camera.position.lerp(new THREE.Vector3(Math.cos(a) * 2600, 620, Math.sin(a) * 2600), Math.min(1, dt * 1.5));
    camera.lookAt(0, 120, 0);
  }
  // bloom pulse decays in EVERY state, else a finish mid-pulse freezes hot bloom on the menu
  bloomPulse = Math.max(0, bloomPulse - dt * 1.4);
  bloom.strength = 0.55 + bloomPulse;

  updateJet(jet, dt, { time, boost: flight.boost, steer: input.state.steer });
  updateWorld(sea, clouds, camera, dt, time);
  if (stormActive) storm.update(dt);
  const bolt = stormActive ? storm.boltIntensity() : 0;
  boltEl.style.opacity = String(bolt * 0.5);
  updateBursts(dt);
  updateEmbers(dt);
  composer.render();
}

function updateAudioTick() {
  audio.updateAudio(flight.speed, flight.boost, time);
}

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
});

// pause when hidden
document.addEventListener('visibilitychange', () => { if (document.hidden && running) { /* keep sim simple: clock delta clamps */ } });

ui.hud.classList.remove('on');
if (import.meta.env.DEV) window.__skyline = { flight, course, jet, ui, input, camera, scene, audio };
loop();