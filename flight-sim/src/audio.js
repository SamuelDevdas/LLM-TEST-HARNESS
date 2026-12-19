// WebAudio: engine drone + wind tied to speed, ring chime, boost whoosh.
// Lazy — AudioContext only starts after a user gesture (Start button).

let ctx = null;
let master, engineOsc, engineGain, engineFilter, windSrc, windGain, windFilter;
let muted = false;

function ensureCtx() {
  if (ctx) return ctx;
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  master = ctx.createGain();
  master.gain.value = 0.5;
  master.connect(ctx.destination);

  // engine: detuned saw pair through lowpass
  engineGain = ctx.createGain(); engineGain.gain.value = 0.0;
  engineFilter = ctx.createBiquadFilter();
  engineFilter.type = 'lowpass'; engineFilter.frequency.value = 320;
  engineOsc = ctx.createOscillator(); engineOsc.type = 'sawtooth';
  const osc2 = ctx.createOscillator(); osc2.type = 'sawtooth'; osc2.detune.value = 8;
  engineOsc.connect(engineFilter); osc2.connect(engineFilter);
  engineFilter.connect(engineGain); engineGain.connect(master);
  engineOsc.start(); osc2.start();
  engineOsc._osc2 = osc2;

  // wind: looped noise through bandpass
  const buf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  windSrc = ctx.createBufferSource(); windSrc.buffer = buf; windSrc.loop = true;
  windFilter = ctx.createBiquadFilter(); windFilter.type = 'bandpass'; windFilter.frequency.value = 900; windFilter.Q.value = 0.6;
  windGain = ctx.createGain(); windGain.gain.value = 0;
  windSrc.connect(windFilter); windFilter.connect(windGain); windGain.connect(master);
  windSrc.start();
  return ctx;
}

export function startAudio() {
  const c = ensureCtx();
  if (c.state === 'suspended') c.resume();
}

export function updateAudio(speed, boost, time) {
  if (!ctx || muted) return;
  const k = Math.min(1, speed / 105);
  engineGain.gain.setTargetAtTime(0.10 + k * 0.10, ctx.currentTime, 0.08);
  engineFilter.frequency.setTargetAtTime(240 + k * 700 + boost * 500, ctx.currentTime, 0.08);
  engineOsc.frequency.setTargetAtTime(52 + k * 40, ctx.currentTime, 0.1);
  engineOsc._osc2.frequency.setTargetAtTime(52.5 + k * 40, ctx.currentTime, 0.1);
  windGain.gain.setTargetAtTime(0.015 + k * 0.05 + boost * 0.05, ctx.currentTime, 0.1);
  windFilter.frequency.setTargetAtTime(700 + k * 900 + boost * 600, ctx.currentTime, 0.1);
}

export function chime() {
  if (!ctx || muted) return;
  const t = ctx.currentTime;
  [880, 1318.5].forEach((f, i) => {
    const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(0.18, t + 0.01 + i * 0.06);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.5 + i * 0.06);
    o.connect(g); g.connect(master);
    o.start(t); o.stop(t + 0.7);
  });
}

export function whoosh() {
  if (!ctx || muted) return;
  const t = ctx.currentTime;
  const len = 0.5;
  const buf = ctx.createBuffer(1, ctx.sampleRate * len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length);
  const src = ctx.createBufferSource(); src.buffer = buf;
  const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = 1.2;
  f.frequency.setValueAtTime(400, t);
  f.frequency.exponentialRampToValueAtTime(2400, t + len);
  const g = ctx.createGain(); g.gain.value = 0.25;
  src.connect(f); f.connect(g); g.connect(master);
  src.start();
}

export function finishFanfare() {
  if (!ctx || muted) return;
  const t = ctx.currentTime;
  [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
    const o = ctx.createOscillator(); o.type = 'triangle'; o.frequency.value = f;
    const g = ctx.createGain();
    const at = t + i * 0.12;
    g.gain.setValueAtTime(0, at);
    g.gain.linearRampToValueAtTime(0.16, at + 0.02);
    g.gain.exponentialRampToValueAtTime(0.001, at + 0.6);
    o.connect(g); g.connect(master);
    o.start(at); o.stop(at + 0.8);
  });
}

export function toggleMute() { muted = !muted; if (master) master.gain.value = muted ? 0 : 0.5; return muted; }
// engine/wind spin-down: setTargetAtTime holds its last value forever, so without
// this the drone keeps humming under the finish card and the menu after every flight
export function engineIdle() {
  if (!ctx || muted) return;
  engineGain.gain.setTargetAtTime(0, ctx.currentTime, 0.25);
  windGain.gain.setTargetAtTime(0, ctx.currentTime, 0.25);
}
export function debugGains() { return ctx ? { state: ctx.state, engine: engineGain.gain.value, wind: windGain.gain.value } : null; }
export function debugCtx() { return ctx; }
export function thunder(dist) {
  if (!ctx || muted) return;
  // distance-delayed rumble: noise burst through a lowpass, ~0.3s per km-ish
  const delay = Math.min(2.5, dist / 900);
  const t = ctx.currentTime + delay;
  const len = 1.6;
  const buf = ctx.createBuffer(1, ctx.sampleRate * len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 1.6);
  const src = ctx.createBufferSource(); src.buffer = buf;
  const f = ctx.createBiquadFilter(); f.type = 'lowpass';
  f.frequency.setValueAtTime(400, t);
  f.frequency.exponentialRampToValueAtTime(80, t + len);
  const g = ctx.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(0.5, t + 0.05);
  g.gain.exponentialRampToValueAtTime(0.001, t + len);
  src.connect(f); f.connect(g); g.connect(master);
  src.start(t);
}

export function isMuted() { return muted; }