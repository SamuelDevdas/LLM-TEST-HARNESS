import * as THREE from 'three';
import { terrainHeight, WORLD } from './world.js';

// Arcade flight model: constant-forward-speed, pitch/yaw from input, banking visuals.
export function createFlight(jetGroup) {
  return {
    pos: new THREE.Vector3(0, 260, 1500),
    heading: Math.PI,          // yaw; forward = (-sin h, 0, -cos h) style handled below
    pitch: 0,
    roll: 0,
    speed: 60,
    boost: 0,                 // 0..1
    alive: true,
    jet: jetGroup,
  };
}

const BASE_SPEED = 62;
const BOOST_SPEED = 105;
const PITCH_RATE = 0.9;       // rad/s
const YAW_RATE = 0.55;        // rad/s at full stick
const AUTO_LEVEL = 0.35;      // pitch drift toward 0
const MIN_ALT = 6;

export function forwardVec(f) {
  const cp = Math.cos(f.pitch), sp = Math.sin(f.pitch);
  return new THREE.Vector3(-Math.sin(f.heading) * cp, sp, -Math.cos(f.heading) * cp);
}

export function updateFlight(f, input, dt, time) {
  const target = input.boostHeld ? BOOST_SPEED : BASE_SPEED;
  f.boost += ((input.boostHeld ? 1 : 0) - f.boost) * Math.min(1, dt * 3);
  f.speed += (target - f.speed) * Math.min(1, dt * 1.6);

  // pitch
  const pitchIn = input.pitch; // -1..1 (up positive)
  f.pitch += pitchIn * PITCH_RATE * dt;
  if (!pitchIn) f.pitch += (0 - f.pitch) * Math.min(1, dt * AUTO_LEVEL * 4);
  f.pitch = THREE.MathUtils.clamp(f.pitch, -0.62, 0.62);

  // yaw: stick steers; banked turns stronger
  const steer = input.steer; // -1..1
  f.heading += steer * YAW_RATE * (0.6 + 0.4 * f.speed / BOOST_SPEED) * dt;
  f.roll += ((steer * 0.9) - f.roll) * Math.min(1, dt * 4);

  // integrate
  const fwd = forwardVec(f);
  f.pos.addScaledVector(fwd, f.speed * dt);

  // world bounds: soft wrap toward island center
  const lim = WORLD.size * 0.46;
  if (Math.abs(f.pos.x) > lim) f.pos.x = Math.sign(f.pos.x) * lim;
  if (Math.abs(f.pos.z) > lim) f.pos.z = Math.sign(f.pos.z) * lim;

  // terrain collision: bounce up + toast handled by caller via callback
  const ground = terrainHeight(f.pos.x, f.pos.z) + MIN_ALT;
  f.pos.y = Math.max(f.pos.y, ground);
  if (f.pitch < -0.5 && f.pos.y <= ground + 0.5) f.pitch = 0.25;

  // visual transform: yaw(Y) -> pitch(X) -> roll(Z), model +Z forward
  f.jet.position.copy(f.pos);
  f.jet.rotation.order = 'YXZ';
  f.jet.rotation.set(-f.pitch, f.heading + Math.PI, f.roll);
}

export function resetFlight(f, pos, heading) {
  f.pos.copy(pos);
  f.heading = heading;
  f.pitch = 0; f.roll = 0; f.speed = BASE_SPEED; f.boost = 0; f.alive = true;
}