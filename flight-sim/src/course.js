import * as THREE from 'three';
import { terrainHeight } from './world.js';

// Course layouts: deterministic gate paths. Spiral = the classic winding run,
// Slalom = lateral zig-zag across the island, Orbit = a ring around the peak.
const LAYOUTS = {
  spiral(t) {
    const ang = t * Math.PI * 2.2 - 0.4;
    const rad = 300 + t * 1450;
    return [Math.cos(ang) * rad * 0.9, Math.sin(ang) * rad * 0.7];
  },
  slalom(t) {
    const x = -1600 + t * 3200;
    const z = Math.sin(t * Math.PI * 2.5) * 750;
    return [x, z];
  },
  orbit(t) {
    const ang = t * Math.PI * 2.1 - 0.6;
    const rad = 1250;
    return [Math.cos(ang) * rad, Math.sin(ang) * rad];
  },
};

// Ring course: 12 gates; collect all to finish.
export function createCourse(scene, layout = 'spiral') {
  const gates = [];
  const group = new THREE.Group();
  scene.add(group);

  const ringGeo = new THREE.TorusGeometry(9, 0.7, 12, 48);
  // unlit neon: rings read at full saturation under any lighting angle
  const ringMat = new THREE.MeshBasicMaterial({ color: '#ffc46a' });
  const doneMat = new THREE.MeshBasicMaterial({ color: '#6fe3d2' });

  // deterministic winding path over the island
  const N = 12;
  const pts = [];
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1);
    const [x, z] = LAYOUTS[layout](t);
    // anchor above terrain with guaranteed clearance (collision floor is terrain+6)
    const y = terrainHeight(x, z) + 45 + 80 * Math.sin(t * Math.PI);
    pts.push(new THREE.Vector3(x, y, z));
  }
  for (let i = 0; i < N; i++) {
    const m = new THREE.Mesh(ringGeo, ringMat.clone());
    m.position.copy(pts[i]);
    // hole axis along the direction of travel (tangent of the path)
    const tangent = i < N - 1
      ? pts[i + 1].clone().sub(pts[i])
      : pts[i].clone().sub(pts[i - 1]);
    if (tangent.lengthSq() > 1e-6) m.lookAt(pts[i].clone().add(tangent));
    group.add(m);
    gates.push({ mesh: m, pos: pts[i].clone(), collected: false });
  }
  // orient first ring toward spawn
  gates[0].mesh.lookAt(new THREE.Vector3(0, 260, 1500));
  return { group, gates, index: 0 };
}

export function updateCourse(course, flightPos, time) {
  const g = course.gates[course.index];
  if (!g) return null;
  // pulse the active gate
  const s = 1 + Math.sin(time * 4) * 0.06;
  g.mesh.scale.setScalar(s);
  // collection check: within radius of gate center
  const d = flightPos.distanceTo(g.pos);
  if (d < 9.5) {
    g.collected = true;
    g.mesh.material.color.set('#6fe3d2');
    course.index++;
    return g;
  }
  return null;
}

export function resetCourse(course) {
  course.index = 0;
  for (const g of course.gates) {
    g.collected = false;
    g.mesh.material.color.set('#ffc46a');
    g.mesh.scale.setScalar(1);
  }
}