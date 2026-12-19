import * as THREE from 'three';

// ---------- deterministic noise ----------
function hash2(x, y) {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return s - Math.floor(s);
}
function smooth(t) { return t * t * (3 - 2 * t); }
function valueNoise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y);
  const xf = x - xi, yf = y - yi;
  const a = hash2(xi, yi), b = hash2(xi + 1, yi), c = hash2(xi, yi + 1), d = hash2(xi + 1, yi + 1);
  const u = smooth(xf), v = smooth(yf);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x, y, oct = 4) {
  let v = 0, amp = 0.5, f = 1;
  for (let i = 0; i < oct; i++) { v += amp * valueNoise(x * f, y * f); amp *= 0.5; f *= 2; }
  return v;
}

export const WORLD = { size: 4200, sea: 0 };

export function terrainHeight(x, z) {
  const s = WORLD.size;
  // island mask: land near center, ocean toward edges
  const d = Math.sqrt(x * x + z * z) / (s * 0.5);
  const mask = Math.max(0, 1 - d * d);
  const n = fbm(x * 0.0016 + 7.3, z * 0.0016 + 2.1, 5);
  const ridge = Math.pow(Math.max(0, n - 0.42), 1.4);
  return mask * (6 + ridge * 340);
}

// ---------- sky ----------
const skyVert = /* glsl */`
  varying vec3 vDir;
  void main() {
    vDir = normalize(position);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`;
const skyFrag = /* glsl */`
  uniform vec3 uTop; uniform vec3 uMid; uniform vec3 uHorizon; uniform vec3 uSunDir; uniform vec3 uSunColor; uniform float uStars;
  varying vec3 vDir;
  void main() {
    float h = clamp(vDir.y, -1.0, 1.0);
    vec3 col = mix(uHorizon, uMid, smoothstep(-0.02, 0.22, h));
    col = mix(col, uTop, smoothstep(0.18, 0.75, h));
    float sd = max(dot(normalize(vDir), normalize(uSunDir)), 0.0);
    float sun = pow(sd, 220.0);
    float glow = pow(sd, 6.0);
    col += uSunColor * (sun * 1.2 + glow * 0.35);
    // star field: quantized direction hash, masked to the upper sky
    vec3 q = floor(vDir * 260.0);
    float sh = fract(sin(dot(q.xz + q.y, vec2(12.9898, 78.233))) * 43758.5453);
    col += vec3(0.85, 0.92, 1.0) * smoothstep(0.994, 1.0, sh) * uStars * smoothstep(0.12, 0.45, h);
    // ordered-ish dither: kills 8-bit gradient banding across the sunset ramp
    col += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 180.0;
    gl_FragColor = vec4(col, 1.0);
  }`;

export function createSky(scene) {
  const geo = new THREE.SphereGeometry(9000, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      uTop: { value: new THREE.Color('#2a1e4f') },
      uMid: { value: new THREE.Color('#b3566e') },
      uHorizon: { value: new THREE.Color('#ffb454') },
      uSunDir: { value: new THREE.Vector3(-0.55, 0.24, -0.83) },
      uSunColor: { value: new THREE.Color('#ffd9a0') },
      uStars: { value: 0 },
    },
    vertexShader: skyVert, fragmentShader: skyFrag,
  });
  const sky = new THREE.Mesh(geo, mat);
  sky.renderOrder = -10;
  scene.add(sky);
  return sky;
}

// ---------- lights + fog ----------
export function createLights(scene) {
  // 50% fog at ~3.8k units: depth cue, not a wall (0.00052 hid the island entirely)
  scene.fog = new THREE.FogExp2('#e8a06a', 0.00018);
  // cinematic three-point: warm key (sun), cool sky ambient, cool camera-side fill —
  // without the cool ambient every hue collapses to brown under the orange key
  const sun = new THREE.DirectionalLight('#ffd9a8', 2.4);
  sun.position.set(-550, 260, -830); // ~16° elevation: golden but terrain-readable (6° crushed flat ground to black)
  scene.add(sun);
  const amb = new THREE.HemisphereLight('#8f7fb8', '#6a4a52', 0.75);
  scene.add(amb);
  // camera-side fill is owned by main.js (it tracks the camera); one owner per light
  return { sun, amb };
}

// ---------- terrain ----------
function detailTexture() {
  // procedural speckle/stipple map: kills the smooth-blob read at close and mid zoom
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  g.fillStyle = '#ffffff';
  g.fillRect(0, 0, 256, 256);
  // stipple in the 200-255 band: micro-variation without shifting the average albedo
  for (let i = 0; i < 5200; i++) {
    const x = hash2(i, 1) * 256, y = hash2(i, 2) * 256;
    const v = 200 + hash2(i, 3) * 55;
    g.fillStyle = `rgb(${v},${v},${v})`;
    g.fillRect(x | 0, y | 0, 1 + (hash2(i, 4) > 0.8 ? 1 : 0), 1);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(64, 64);
  return tex;
}

export function createTerrain(scene) {
  const seg = 220, size = WORLD.size;
  const geo = new THREE.PlaneGeometry(size, size, seg, seg);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const cSand = new THREE.Color('#e9b877'), cLagoon = new THREE.Color('#2fa3a8'),
        cGrass = new THREE.Color('#4e9a52'), cRock = new THREE.Color('#6b5a66'),
        cSnow = new THREE.Color('#f4e3d9');
  const tmp = new THREE.Color(), tint = new THREE.Color();
  const cWarm = new THREE.Color('#d8956a'), cCool = new THREE.Color('#5a8f74');
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i);
    const h = terrainHeight(x, z);
    pos.setY(i, h);
    if (h < 4) tmp.copy(cSand).lerp(cLagoon, (1 - h / 4) * 0.8);
    else if (h < 12) tmp.copy(cSand).lerp(cGrass, (h - 4) / 8);
    else if (h < 60) tmp.copy(cGrass).lerp(cRock, (h - 12) / 48);
    else if (h < 120) tmp.copy(cGrass).lerp(cRock, (h - 60) / 60);
    else tmp.copy(cRock).lerp(cSnow, Math.min(1, (h - 120) / 90));
    // three octaves of smooth variation: patches, gradient, ripple — never per-vertex
    // white noise (that reads as banding at 19-unit quads)
    const v = 0.97 + 0.16 * valueNoise(x * 0.0011 + 7, z * 0.0011 + 7)
                    + 0.10 * valueNoise(x * 0.004, z * 0.004)
                    + 0.06 * valueNoise(x * 0.05, z * 0.05);
    // hue patches: warm ochre vs cool vegetation, so the island reads zoned not uniform
    const pn = valueNoise(x * 0.0013 + 3, z * 0.0013 + 3);
    tint.copy(cWarm).lerp(cCool, pn);
    colors[i * 3] = tmp.r * v * tint.r; colors[i * 3 + 1] = tmp.g * v * tint.g; colors[i * 3 + 2] = tmp.b * v * tint.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, metalness: 0, map: detailTexture() });
  const mesh = new THREE.Mesh(geo, mat);
  scene.add(mesh);
  return mesh;
}

// ---------- sea ----------
const seaVert = /* glsl */`
  uniform float uTime;
  varying vec3 vWorld;
  varying float vWave;
  void main() {
    vec3 p = position;
    float w = sin(p.x * 0.021 + uTime * 0.9) * cos(p.z * 0.024 - uTime * 0.7)
            + 0.5 * sin((p.x + p.z) * 0.011 + uTime * 0.5)
            + 0.4 * sin((p.x - p.z) * 0.017 - uTime * 0.6);
    p.y += w * 3.2; // vertical displacement (plane is XZ after rotateX bake)
    vWave = w;
    vec4 wp = modelMatrix * vec4(p, 1.0);
    vWorld = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }`;
const seaFrag = /* glsl */`
  uniform float uTime; uniform vec3 uDeep; uniform vec3 uShallow; uniform vec3 uSunDir; uniform vec3 uCam;
  uniform vec3 uHaze; uniform vec3 uGlint;
  varying vec3 vWorld; varying float vWave;
  // island height field, ported 1:1 from terrainHeight() in world.js so shoreline
  // foam needs no depth-texture pass (deterministic, same constants)
  float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash2(i), hash2(i + vec2(1.0, 0.0)), u.x),
               mix(hash2(i + vec2(0.0, 1.0)), hash2(i + vec2(1.0, 1.0)), u.x), u.y);
  }
  float terrainH(vec2 xz) {
    float d = length(xz) / 2100.0;
    float mask = max(0.0, 1.0 - d * d);
    float n = vnoise(xz * 0.0016 + vec2(7.3, 2.1)) * 0.5
            + vnoise(xz * 0.0032 + vec2(7.3, 2.1)) * 0.25
            + vnoise(xz * 0.0064 + vec2(7.3, 2.1)) * 0.125
            + vnoise(xz * 0.0128 + vec2(7.3, 2.1)) * 0.0625
            + vnoise(xz * 0.0256 + vec2(7.3, 2.1)) * 0.03125;
    float ridge = pow(max(0.0, n - 0.42), 1.4);
    return mask * (6.0 + ridge * 340.0);
  }
  void main() {
    vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
    vec3 view = normalize(uCam - vWorld);
    float fres = pow(1.0 - max(dot(n, view), 0.0), 2.2);
    vec3 col = mix(uDeep, uShallow, 0.35 + 0.3 * vWave + 0.45 * fres);
    // grazing-angle sky mirror, tightened to the horizon band (a uniform wash reads as mud)
    col += uGlint * pow(fres, 4.0) * 0.12;
    float spec = pow(max(dot(reflect(-normalize(uSunDir), n), view), 0.0), 42.0);
    col += uGlint * spec * 1.35;
    // animated glitter: interference sparkle riding the crest band
    float sp = sin(vWorld.x * 0.55 + uTime * 2.3) * sin(vWorld.z * 0.47 - uTime * 1.9);
    col += uGlint * smoothstep(0.86, 1.0, sp) * 0.55;
    // shoreline foam: a tight lapped band where the island meets the sea
    // (wide bands read as white stripes across the whole lagoon ring)
    float h = terrainH(vWorld.xz);
    float shore = 1.0 - smoothstep(1.0, 4.0, h);
    float lap = 0.5 + 0.5 * sin(uTime * 1.8 + vWorld.x * 0.25 + vWorld.z * 0.18);
    col = mix(col, vec3(0.93, 0.96, 0.97), shore * lap * 0.6);
    // match the scene FogExp2 so far water melts into the horizon
    float dist = length(uCam - vWorld);
    col = mix(col, uHaze, 1.0 - exp(-dist * 0.00009));
    gl_FragColor = vec4(col, 0.96);
  }`;

export function createSea(scene) {
  const geo = new THREE.PlaneGeometry(16000, 16000, 96, 96);
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.ShaderMaterial({
    transparent: true,
    uniforms: {
      uTime: { value: 0 },
      uDeep: { value: new THREE.Color('#1d3a66') },
      uShallow: { value: new THREE.Color('#2fa3b8') },
      uSunDir: { value: new THREE.Vector3(-0.55, 0.24, -0.83) },
      uCam: { value: new THREE.Vector3() },
      uHaze: { value: new THREE.Color('#e8a06a') },
      uGlint: { value: new THREE.Color('#ffc780') },
    },
    vertexShader: seaVert, fragmentShader: seaFrag,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.y = 0.4;
  scene.add(mesh);
  return mesh;
}

// ---------- clouds ----------
function cloudTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, 256, 256);
  const blobs = 34;
  for (let i = 0; i < blobs; i++) {
    const x = 128 + (hash2(i, 1) - 0.5) * 160;
    const y = 128 + (hash2(i, 2) - 0.5) * 62;
    const r = 15 + hash2(i, 3) * 30;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, 'rgba(255,242,226,0.95)');
    g.addColorStop(0.5, 'rgba(255,232,210,0.6)');
    g.addColorStop(1, 'rgba(255,232,210,0)');
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function createClouds(scene, count = 46) {
  const tex = cloudTexture();
  const group = new THREE.Group();
  const tints = ['#ffd9c0', '#e8b8a0', '#8a76a8', '#f4e3d9'];
  for (let i = 0; i < count; i++) {
    const mat = new THREE.SpriteMaterial({
      map: tex, transparent: true, depthWrite: false,
      color: tints[Math.floor(hash2(i, 8) * tints.length)],
      opacity: 0.32 + hash2(i, 9) * 0.26,
    });
    const s = new THREE.Sprite(mat);
    const ang = hash2(i, 4) * Math.PI * 2;
    const rad = 900 + hash2(i, 5) * 3200;
    s.position.set(Math.cos(ang) * rad, 470 + hash2(i, 6) * 430, Math.sin(ang) * rad);
    const sc = 170 + hash2(i, 7) * 280;
    s.scale.set(sc, sc * 0.45, 1);
    group.add(s);
  }
  scene.add(group);
  return group;
}

export function updateWorld(sea, clouds, camera, dt, time) {
  sea.material.uniforms.uTime.value = time;
  sea.material.uniforms.uCam.value.copy(camera.position);
  clouds.rotation.y += dt * 0.004;
}

// ---------- moods: one source of truth for sky/sea/light palette ----------
export const MOODS = {
  sunset: {
    top: '#2a1e4f', mid: '#b3566e', horizon: '#ffb454', sun: '#ffd9a0', sunI: 2.4,
    ambSky: '#8f7fb8', ambGround: '#6a4a52', ambI: 0.75,
    fog: '#e8a06a', fogD: 0.00018, deep: '#1d3a66', shallow: '#2fa3b8',
    haze: '#e8a06a', glint: '#ffc780', stars: 0, clouds: ['#ffd9c0', '#e8b8a0', '#8a76a8', '#f4e3d9'], rain: false,
  },
  night: {
    top: '#070b26', mid: '#141c4a', horizon: '#3a4a7a', sun: '#cfe0ff', sunI: 1.1,
    ambSky: '#2a3550', ambGround: '#141a26', ambI: 0.35,
    fog: '#16203a', fogD: 0.00022, deep: '#0a1a3a', shallow: '#123a5a',
    haze: '#16203a', glint: '#9fc4e8', stars: 1, clouds: ['#2a3550', '#3a4666', '#222c44', '#46527a'], rain: false,
  },
  storm: {
    top: '#23232e', mid: '#3c3c48', horizon: '#6a6a78', sun: '#d8d8e0', sunI: 1.1,
    ambSky: '#4a4a58', ambGround: '#2e2e38', ambI: 0.5,
    fog: '#4a4a58', fogD: 0.00035, deep: '#16242e', shallow: '#2a4a52',
    haze: '#4a4a58', glint: '#b8c4cc', stars: 0, clouds: ['#5a5a66', '#4a4a56', '#666672', '#3c3c46'], rain: true,
  },
};

export function applyMood(name, refs) {
  const m = MOODS[name];
  if (!m) return;
  const u = refs.sky.material.uniforms;
  u.uTop.value.set(m.top); u.uMid.value.set(m.mid); u.uHorizon.value.set(m.horizon);
  u.uSunColor.value.set(m.sun); u.uStars.value = m.stars;
  refs.sun.color.set(m.sun); refs.sun.intensity = m.sunI;
  refs.amb.color.set(m.ambSky); refs.amb.groundColor.set(m.ambGround); refs.amb.intensity = m.ambI;
  refs.fill.color.set(m.glint); refs.fill.intensity = m.sunI * 0.22;
  refs.sea.material.uniforms.uDeep.value.set(m.deep);
  refs.sea.material.uniforms.uShallow.value.set(m.shallow);
  refs.sea.material.uniforms.uHaze.value.set(m.haze);
  refs.sea.material.uniforms.uGlint.value.set(m.glint);
  refs.scene.fog.color.set(m.fog); refs.scene.fog.density = m.fogD;
  refs.clouds.children.forEach((s, i) => s.material.color.set(m.clouds[i % m.clouds.length]));
  refs.rainEl.classList.toggle('on', m.rain);
}