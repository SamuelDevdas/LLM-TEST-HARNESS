// Input: keyboard (WASD/arrows + Shift boost) and touch (virtual stick + boost button).
const GAME_KEYS = new Set([
  'KeyW', 'KeyA', 'KeyS', 'KeyD',
  'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
  'ShiftLeft', 'ShiftRight', 'Space',
]);

export function createInput() {
  const state = { pitch: 0, steer: 0, boostHeld: false };
  const keys = new Set();
  let stickId = null, cx = 0, cy = 0;
  let touchBoost = false, boostId = null;

  window.addEventListener('keydown', (e) => {
    if (GAME_KEYS.has(e.code)) e.preventDefault(); // stop page scroll / button re-activation
    keys.add(e.code);
    if (e.repeat) return;
    if (e.code === 'KeyM') window.dispatchEvent(new CustomEvent('msrf-mute'));
  });
  window.addEventListener('keyup', (e) => keys.delete(e.code));
  const releaseAll = () => { keys.clear(); touchBoost = false; boostId = null; };
  window.addEventListener('blur', releaseAll);
  document.addEventListener('visibilitychange', () => { if (document.hidden) releaseAll(); });

  // touch stick
  const stick = document.querySelector('.touch .stick');
  const knob = stick?.querySelector('i');
  const boostBtn = document.querySelector('.touch .boost-btn');

  function stickVec(dx, dy) {
    const R = 52;
    const mag = Math.min(1, Math.hypot(dx, dy) / R);
    const ang = Math.atan2(dy, dx);
    state.steer = -mag * Math.cos(ang); // drag right = turn right
    state.pitch = -mag * Math.sin(ang); // up = climb
    if (knob) {
      const kx = Math.cos(ang) * Math.min(mag, 1) * R;
      const ky = Math.sin(ang) * Math.min(mag, 1) * R;
      knob.style.transform = `translate(calc(-50% + ${kx}px), calc(-50% + ${ky}px))`;
    }
  }
  function stickRelease() {
    state.steer = 0; state.pitch = 0; stickId = null;
    if (knob) knob.style.transform = 'translate(-50%, -50%)';
  }

  if (stick) {
    stick.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      stickId = e.pointerId;
      const r = stick.getBoundingClientRect();
      cx = r.left + r.width / 2; cy = r.top + r.height / 2;
      stickVec(e.clientX - cx, e.clientY - cy);
      stick.setPointerCapture(e.pointerId);
    });
    stick.addEventListener('pointermove', (e) => {
      if (e.pointerId === stickId) stickVec(e.clientX - cx, e.clientY - cy);
    });
    const up = (e) => { if (e.pointerId === stickId) stickRelease(); };
    stick.addEventListener('pointerup', up);
    stick.addEventListener('pointercancel', up);
    stick.addEventListener('contextmenu', (e) => e.preventDefault());
  }
  if (boostBtn) {
    boostBtn.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      boostId = e.pointerId; touchBoost = true;
      boostBtn.setPointerCapture(e.pointerId);
    });
    const up = (e) => { if (e.pointerId === boostId) { boostId = null; touchBoost = false; } };
    boostBtn.addEventListener('pointerup', up);
    boostBtn.addEventListener('pointercancel', up);
    boostBtn.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  function sample() {
    // keyboard overrides stick when keys held
    const up = keys.has('KeyW') || keys.has('ArrowUp');
    const down = keys.has('KeyS') || keys.has('ArrowDown');
    const left = keys.has('KeyA') || keys.has('ArrowLeft');
    const right = keys.has('KeyD') || keys.has('ArrowRight');
    if (up || down) state.pitch = (up ? 1 : 0) - (down ? 1 : 0);
    else if (stickId === null) state.pitch *= 0.9; // decay toward stick value
    if (left || right) state.steer = (left ? 1 : 0) - (right ? 1 : 0); // D = turn right
    else if (stickId === null) state.steer *= 0.9;
    state.boostHeld = keys.has('ShiftLeft') || keys.has('ShiftRight') || keys.has('Space') || touchBoost;
  }

  return { state, sample };
}