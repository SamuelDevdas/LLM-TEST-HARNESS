// HUD + overlays, built as DOM (no framework). One source of truth for UI state.
export function createUI(app) {
  const hud = document.createElement('div');
  hud.className = 'hud';
  hud.innerHTML = `
    <div class="pod spd"><span class="label">Speed</span><span class="value" id="spd">0</span><span class="unit">KTS</span></div>
    <div class="pod alt"><span class="label">Altitude</span><span class="value" id="alt">0</span><span class="unit">M</span></div>
    <div class="topbar">
      <div class="chip"><span class="label">Gates</span><span class="value" id="gates">0/12</span></div>
      <div class="chip"><span class="label">Time</span><span class="value" id="time">0:00</span></div>
      <div class="chip"><span class="label">Score</span><span class="value" id="score">0</span></div>
    </div>
    <div class="boost"><i id="boost"></i></div>
    <div class="toast" id="toast"></div>
  `;
  app.appendChild(hud);

  const touch = document.createElement('div');
  touch.className = 'touch';
  touch.innerHTML = `<div class="stick"><i></i></div><button class="boost-btn" type="button">BOOST</button>`;
  app.appendChild(touch);
  if (matchMedia('(pointer: coarse)').matches) touch.classList.add('on');

  const start = document.createElement('div');
  start.className = 'overlay';
  start.innerHTML = `
    <div class="card">
      <div class="kicker">Arcade flight</div>
      <h1>SKYLINE</h1>
      <p class="sub">Fly the golden-hour course. Thread all 12 gates — the ocean is forgiving, the island is not.</p>
      <div class="picks">
        <span class="pk-label">Course</span>
        <button class="pick on" data-k="course" data-v="spiral" type="button">Spiral</button>
        <button class="pick" data-k="course" data-v="slalom" type="button">Slalom</button>
        <button class="pick" data-k="course" data-v="orbit" type="button">Orbit</button>
      </div>
      <div class="picks">
        <span class="pk-label">Mood</span>
        <button class="pick on" data-k="mood" data-v="sunset" type="button">Sunset</button>
        <button class="pick" data-k="mood" data-v="night" type="button">Night</button>
        <button class="pick" data-k="mood" data-v="storm" type="button">Storm</button>
      </div>
      <div class="keys">
        <span><b>W/S</b> climb & dive</span>
        <span><b>A/D</b> steer</span>
        <span><b>Shift / Space</b> boost</span>
        <span><b>M</b> sound</span>
      </div>
      <button class="btn" id="startBtn" type="button">Start flight</button>
    </div>`;
  app.appendChild(start);

  // picker state: one active chip per group; notify the app on change
  const picks = { course: 'spiral', mood: 'sunset' };
  let onPick = null;
  start.querySelectorAll('.pick').forEach((b) => {
    b.addEventListener('click', () => {
      picks[b.dataset.k] = b.dataset.v;
      start.querySelectorAll(`.pick[data-k="${b.dataset.k}"]`).forEach((x) => x.classList.toggle('on', x === b));
      b.blur();
      if (onPick) onPick(b.dataset.k, b.dataset.v);
    });
  });

  const finish = document.createElement('div');
  finish.className = 'overlay off';
  finish.innerHTML = `
    <div class="card">
      <div class="kicker">Course complete</div>
      <h1 id="finTitle">CLEARED</h1>
      <div class="stats">
        <div><span class="value" id="finTime">0:00</span><span class="label">Time</span></div>
        <div><span class="value" id="finScore">0</span><span class="label">Score</span></div>
        <div><span class="value" id="finGates">12/12</span><span class="label">Gates</span></div>
      </div>
      <button class="btn" id="againBtn" type="button">Fly again</button>
    </div>`;
  app.appendChild(finish);

  const $ = (id) => document.querySelector('#' + id);
  let toastTimer = null;

  return {
    hud, touch, start, finish,
    setSpeed: (v) => { $('spd').textContent = v; },
    setAlt: (v) => { $('alt').textContent = v; },
    setGates: (a, b) => { $('gates').textContent = `${a}/${b}`; },
    setTime: (s) => { const m = Math.floor(s / 60), ss = Math.floor(s % 60); $('time').textContent = `${m}:${String(ss).padStart(2, '0')}`; },
    setScore: (v) => { $('score').textContent = v; },
    setBoost: (v) => { $('boost').style.width = `${Math.round(v * 100)}%`; },
    toast(msg, bad = false) {
      const t = $('toast');
      t.textContent = msg;
      t.classList.toggle('bad', bad);
      t.classList.add('on');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => t.classList.remove('on'), 1400);
    },
    showStart: (on) => start.classList.toggle('off', !on),
    showFinish: (on, data) => {
      finish.classList.toggle('off', !on);
      if (on && data) {
        $('finTime').textContent = data.time;
        $('finScore').textContent = data.score;
        $('finGates').textContent = data.gates;
        $('finTitle').textContent = data.title || 'CLEARED';
      }
    },
    onStart: (fn) => start.querySelector('#startBtn').addEventListener('click', (e) => { e.currentTarget.blur(); fn(); }),
    onPick: (fn) => { onPick = fn; },
    picks,
    onAgain: (fn) => finish.querySelector('#againBtn').addEventListener('click', (e) => { e.currentTarget.blur(); fn(); }),
  };
}