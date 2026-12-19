import * as THREE from 'three';

// Stylized low-poly jet, forward = +Z in model space (we orient via lookAt logic).
export function createJet(scene) {
  const g = new THREE.Group();

  const body = new THREE.MeshStandardMaterial({ color: '#f2e9dc', roughness: 0.35, metalness: 0.15 });
  const trim = new THREE.MeshStandardMaterial({ color: '#ff7e5f', roughness: 0.4, metalness: 0.1 });
  const dark = new THREE.MeshStandardMaterial({ color: '#2a2440', roughness: 0.6 });
  const glass = new THREE.MeshStandardMaterial({ color: '#6fe3d2', roughness: 0.1, metalness: 0.6, emissive: '#1a4a44' });

  // fuselage
  const fus = new THREE.Mesh(new THREE.CapsuleGeometry(0.55, 3.4, 6, 12), body);
  fus.rotation.x = Math.PI / 2;
  g.add(fus);
  // nose
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.5, 1.1, 12), trim);
  nose.rotation.x = Math.PI / 2;
  nose.position.z = 2.75;
  g.add(nose);
  // canopy
  const can = new THREE.Mesh(new THREE.SphereGeometry(0.42, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), glass);
  can.scale.set(1, 0.62, 1.5);
  can.position.set(0, 0.42, 0.9);
  g.add(can);
  // wings (delta)
  const wingShape = new THREE.Shape();
  wingShape.moveTo(0, 0);
  wingShape.lineTo(-3.4, 1.6);
  wingShape.lineTo(-3.1, 2.3);
  wingShape.lineTo(0, 1.3);
  const wingGeo = new THREE.ExtrudeGeometry(wingShape, { depth: 0.14, bevelEnabled: false });
  const wingR = new THREE.Mesh(wingGeo, body);
  wingR.rotation.x = -Math.PI / 2; // shape in XZ
  wingR.position.set(0.3, -0.1, -0.6);
  g.add(wingR);
  const wingL = wingR.clone();
  wingL.scale.x = -1;
  wingL.position.x = -0.3;
  g.add(wingL);
  // tail fin
  const fin = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.3, 1.1), trim);
  fin.position.set(0, 0.85, -2.1);
  g.add(fin);
  // engines
  for (const sx of [-1, 1]) {
    const eng = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 0.9, 10), dark);
    eng.rotation.x = Math.PI / 2;
    eng.position.set(sx * 0.85, -0.15, -2.0);
    g.add(eng);
  }
  // engine glow sprites
  const glowTex = makeGlowTexture();
  const glows = [];
  for (const sx of [-1, 1]) {
    const m = new THREE.SpriteMaterial({ map: glowTex, color: '#ffb454', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const s = new THREE.Sprite(m);
    s.position.set(sx * 0.85, -0.15, -2.5);
    s.scale.setScalar(1.1);
    g.add(s); glows.push(s);
  }

  scene.add(g);

  // contrail particle pool
  const trail = new THREE.Group();
  scene.add(trail);
  const trailSprites = [];
  for (let i = 0; i < 160; i++) {
    const m = new THREE.SpriteMaterial({ map: glowTex, color: '#ffe8c8', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending });
    const s = new THREE.Sprite(m);
    s.visible = false;
    trail.add(s);
    trailSprites.push({ s, life: 0, max: 0, vel: new THREE.Vector3() });
  }
  let trailTimer = 0;

  // wingtip vortex pool: cyan ribbons shed in hard turns
  const vortSprites = [];
  for (let i = 0; i < 90; i++) {
    const m = new THREE.SpriteMaterial({ map: glowTex, color: '#9fd8e8', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending });
    const s = new THREE.Sprite(m);
    s.visible = false;
    trail.add(s);
    vortSprites.push({ s, life: 0, max: 0 });
  }
  let vortTimer = 0;

  return { group: g, glows, trailSprites, trailTimer, vortSprites, vortTimer };
}

function makeGlowTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const ctx = c.getContext('2d');
  const gr = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)');
  gr.addColorStop(0.4, 'rgba(255,255,255,0.5)');
  gr.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = gr;
  ctx.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function updateJet(jet, dt, state) {
  // engine glow pulse: amber at idle, white-hot at full burn
  const pulse = 0.9 + Math.sin(state.time * 9) * 0.12 + state.boost * 0.9;
  for (const s of jet.glows) {
    s.scale.setScalar(1.0 * pulse);
    s.material.color.set(state.boost > 0.5 ? '#fff3d8' : '#ffb454');
  }
  // contrail: emit from wingtips when boosting
  jet.trailTimer -= dt;
  if (jet.trailTimer <= 0 && state.boost > 0.4) {
    jet.trailTimer = 0.012;
    const slot = jet.trailSprites.find(t => t.life <= 0);
    if (slot) {
      slot.life = slot.max = 0.9;
      slot.s.visible = true;
      const back = new THREE.Vector3(0, 0, -2.2).applyQuaternion(jet.group.quaternion);
      slot.s.position.copy(jet.group.position).add(back);
      slot.s.material.opacity = 0.3;
      slot.s.scale.setScalar(0.55);
    }
  }
  for (const t of jet.trailSprites) {
    if (t.life > 0) {
      t.life -= dt;
      const k = Math.max(0, t.life / t.max);
      t.s.material.opacity = 0.3 * k;
      t.s.scale.setScalar(0.55 + (1 - k) * 1.8);
      if (t.life <= 0) t.s.visible = false;
    }
  }

  // wingtip vortices: shed cyan ribbons in hard turns, mirroring the turn direction
  const turn = state.steer || 0;
  jet.vortTimer -= dt;
  if (Math.abs(turn) > 0.25 && jet.vortTimer <= 0) {
    jet.vortTimer = 0.02;
    const side = turn > 0 ? 1 : -1;
    const tip = new THREE.Vector3(side * 3.2, 0.05, 1.2).applyQuaternion(jet.group.quaternion).add(jet.group.position);
    const slot = jet.vortSprites.find(t => t.life <= 0);
    if (slot) {
      slot.life = slot.max = 0.6;
      slot.s.visible = true;
      slot.s.position.copy(tip);
      slot.s.material.opacity = 0.5;
      slot.s.scale.setScalar(0.3);
    }
  }
  for (const t of jet.vortSprites) {
    if (t.life > 0) {
      t.life -= dt;
      const k = Math.max(0, t.life / t.max);
      t.s.material.opacity = 0.5 * k;
      t.s.scale.setScalar(0.3 + (1 - k) * 1.4);
      if (t.life <= 0) t.s.visible = false;
    }
  }
}