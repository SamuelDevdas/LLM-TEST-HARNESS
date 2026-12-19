import * as THREE from 'three';

// Procedural storm lightning (after gamecrew.ai / tosijs patterns):
// a jagged fractal channel with side branches, rendered as one additive core
// tube + one wide halo tube, flickering through a few return strokes, with a
// scene-lighting flash and distance-delayed thunder.
export function createStorm(scene, camera, onThunder) {
  const coreMat = new THREE.MeshBasicMaterial({ color: '#eef4ff', transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false });
  const haloMat = new THREE.MeshBasicMaterial({ color: '#8fb4ff', transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false });
  const core = new THREE.Mesh(new THREE.BufferGeometry(), coreMat);
  const halo = new THREE.Mesh(new THREE.BufferGeometry(), haloMat);
  core.visible = halo.visible = false;
  scene.add(core, halo);

  let strikes = []; // active bolts: {age, strokes, seed}
  let next = 2 + Math.random() * 4;

  function boltPath(seed, top, bottom) {
    // seeded RNG so one bolt's main + branches stay consistent within a strike
    let s = seed;
    const rand = () => { s = (s * 16807 + 12345) % 2147483647; return (s % 1000) / 1000; };
    const pts = [];
    const n = 22;
    let x = 0, z = 0;
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      x += (rand() - 0.5) * 90;
      z += (rand() - 0.5) * 90;
      pts.push(new THREE.Vector3(x * t, top + (bottom - top) * t, z * t));
    }
    const branches = [];
    for (let b = 0; b < 3; b++) {
      const from = pts[4 + Math.floor(rand() * (n - 10))];
      const bp = [from.clone()];
      let bx = 0, bz = 0;
      const len = 5 + Math.floor(rand() * 6);
      for (let i = 1; i <= len; i++) {
        bx += (rand() - 0.5) * 70;
        bz += (rand() - 0.5) * 70;
        bp.push(bp[i - 1].clone().add(new THREE.Vector3(bx * 0.4, (bottom - top) / n * 0.8, bz * 0.4)));
      }
      branches.push(bp);
    }
    return { pts, branches };
  }

  function tube(points, radius) {
    const curve = new THREE.CatmullRomCurve3(points);
    return new THREE.TubeGeometry(curve, points.length * 2, radius, 6, false);
  }

  function strike(dist) {
    // one bolt at a time: a new strike replaces any live one, so the old
    // envelope can never repaint the new bolt's geometry mid-flicker
    strikes = [];
    const seed = Math.random() * 100;
    const ang = Math.random() * Math.PI * 2;
    const r = 300 + Math.random() * 900;
    const cx = camera.position.x + Math.cos(ang) * r;
    const cz = camera.position.z + Math.sin(ang) * r;
    const { pts, branches } = boltPath(seed, 620 + Math.random() * 160, 0);
    const shift = new THREE.Vector3(cx, 0, cz);
    core.geometry.dispose(); halo.geometry.dispose();
    core.geometry = mergeGeos(buildTubes(pts, branches, shift), 1.4);
    halo.geometry = mergeGeos(buildTubes(pts, branches, shift), 5.0);
    core.visible = halo.visible = true;
    strikes.push({ age: 0, dist });
    if (onThunder) onThunder(dist);
  }

  function buildTubes(pts, branches, shift) {
    const list = [tube(pts.map(p => p.clone().add(shift)), 1.4)];
    for (const bp of branches) list.push(tube(bp.map(p => p.clone().add(shift)), 0.7));
    return list;
  }

  function mergeGeos(list, radius) {
    // rebuild as one tube per group is wasteful; instead merge positions manually
    const positions = [], indices = [];
    let offset = 0;
    for (const g of list) {
      const pos = g.attributes.position, idx = g.index;
      for (let i = 0; i < pos.count; i++) positions.push(pos.getX(i), pos.getY(i), pos.getZ(i));
      for (let i = 0; i < idx.count; i++) indices.push(idx.getX(i) + offset);
      offset += pos.count;
      g.dispose();
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setIndex(indices);
    return geo;
  }

  return {
    update(dt) {
      next -= dt;
      if (next <= 0) {
        next = 3 + Math.random() * 6;
        strike(Math.round(400 + Math.random() * 1600));
      }
      for (const s of strikes) {
        s.age += dt;
        // multi-stroke return flicker: bright-dim-bright envelope over ~0.45s
        const a = s.age;
        let env = 0;
        if (a < 0.45) {
          const f = Math.sin(a * 60) * 0.5 + 0.5;
          env = (a < 0.08 ? 1 : a < 0.16 ? 0.25 : a < 0.24 ? 0.9 : a < 0.3 ? 0.2 : 0.55 * (1 - (a - 0.3) / 0.15)) * (0.6 + f * 0.4);
        }
        coreMat.opacity = env;
        haloMat.opacity = env * 0.35;
        if (a >= 0.45) s.dead = true;
      }
      strikes = strikes.filter(s => !s.dead);
      if (!strikes.length) core.visible = halo.visible = false;
    },
    reset() {
      strikes = [];
      core.visible = halo.visible = false;
      coreMat.opacity = 0; haloMat.opacity = 0;
      next = 2 + Math.random() * 4;
    },
    boltIntensity() {
      // 0..1 scene-flash amount for the nearest active bolt (cloud glow / sky lift)
      let m = 0;
      for (const s of strikes) {
        const a = s.age;
        if (a < 0.45) m = Math.max(m, (a < 0.08 ? 1 : a < 0.16 ? 0.3 : a < 0.24 ? 0.8 : 0.4) * (1 - s.dist / 2400));
      }
      return m;
    },
  };
}