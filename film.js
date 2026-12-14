// ANALOG NIGHT — SIDE A (20 s, 1920x1080 @ 30fps)
// Built with the 3d-animator kit: pure function of t, linear HDR sub-frame accumulation,
// thin-lens DoF, motion blur, jittered soft shadows, cosine sky fill, bloom, and ACES grade.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { W, H, clamp, lerp, seg, smooth, easeOut, easeInOut, backOut, spring, halton, hash } from './lib.js';
import { setStyle } from './styles.js';

export const total = 20.0;
const SHUTTER = 0.5 / 30;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ---------- renderer: linear HDR + single grade pass ----------
const stage = document.getElementById('stage');
const renderer = new THREE.WebGLRenderer({ canvas: stage, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 });
const accum = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, depthBuffer: false });

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x05050a);

// ---------- procedural textures (deterministic, zero external fetches) ----------
function makeWalnutTex() {
  const c = Object.assign(document.createElement('canvas'), { width: 1024, height: 512 });
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#472a17'; ctx.fillRect(0, 0, 1024, 512);
  for (let y = 0; y < 512; y++) {
    const wave = Math.sin(y * 0.07) * 14 + Math.sin(y * 0.21 + 1.3) * 6;
    const tone = 0.82 + 0.32 * hash(Math.floor(y * 0.65) + 17);
    const r = Math.floor(68 * tone), g = Math.floor(40 * tone), b = Math.floor(22 * tone);
    ctx.fillStyle = `rgb(${r},${g},${b})`;
    ctx.fillRect(0, y, 1024, 1);
    if (hash(y + 91) > 0.72) {
      ctx.fillStyle = 'rgba(22,11,5,0.22)';
      ctx.fillRect(0, y + wave * 0.04, 1024, 1.5);
    }
  }
  for (let i = 0; i < 65; i++) {
    const y = hash(i + 200) * 512;
    ctx.strokeStyle = `rgba(28,14,6,${0.12 + 0.18 * hash(i + 300)})`;
    ctx.lineWidth = 1 + 2.5 * hash(i + 400);
    ctx.beginPath();
    for (let x = 0; x <= 1024; x += 32) {
      const yy = y + Math.sin(x * 0.008 + i) * 7 + Math.cos(x * 0.02 + i * 2) * 2.5;
      if (x === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
    }
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.anisotropy = 8;
  return tex;
}

function makeBrushedMetalTex() {
  const c = Object.assign(document.createElement('canvas'), { width: 512, height: 256 });
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#bfc4cc'; ctx.fillRect(0, 0, 512, 256);
  for (let y = 0; y < 256; y++) {
    const v = 180 + Math.floor((hash(y + 11) - 0.5) * 26);
    ctx.fillStyle = `rgb(${v},${v + 2},${v + 5})`;
    ctx.fillRect(0, y, 512, 1);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.anisotropy = 8;
  return tex;
}

function makeVinylTex() {
  const S = 1024, c = Object.assign(document.createElement('canvas'), { width: S, height: S });
  const ctx = c.getContext('2d'), cx = S / 2, cy = S / 2;
  ctx.fillStyle = '#0e0f13'; ctx.fillRect(0, 0, S, S);
  // Subtle specular anisotropic wedge highlights baked softly + fine concentric grooves
  for (let r = 175; r < 496; r += 2.2) {
    const band = (r > 275 && r < 284) || (r > 382 && r < 390);
    const bright = band ? 32 : 15 + Math.floor(14 * hash(Math.floor(r * 3.1)));
    ctx.strokeStyle = `rgb(${bright},${bright + 1},${bright + 4})`;
    ctx.lineWidth = band ? 1.6 : 0.9;
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
  }
  // Burnt-orange & warm-cream center label
  ctx.fillStyle = '#d95b26'; ctx.beginPath(); ctx.arc(cx, cy, 168, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#f2e6cf'; ctx.beginPath(); ctx.arc(cx, cy, 152, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#d95b26'; ctx.fillRect(cx - 152, cy - 18, 304, 36);
  // Label typography
  ctx.fillStyle = '#1b1410'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.font = '800 28px "Helvetica Neue", Arial, sans-serif';
  ctx.fillText('ANALOG NIGHT', cx, cy - 72);
  ctx.font = '600 18px Menlo, Consolas, monospace';
  ctx.fillText('33 1/3 RPM  ·  STEREO', cx, cy + 72);
  ctx.fillStyle = '#fff5e6'; ctx.font = '800 22px Menlo, Consolas, monospace';
  ctx.fillText('SIDE  A', cx, cy + 1);
  // Center spindle hole
  ctx.fillStyle = '#121212'; ctx.beginPath(); ctx.arc(cx, cy, 14, 0, Math.PI * 2); ctx.fill();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return tex;
}

function makeContactTex() {
  const c = Object.assign(document.createElement('canvas'), { width: 128, height: 128 });
  const ctx = c.getContext('2d'), g = ctx.createRadialGradient(64, 64, 10, 64, 64, 64);
  g.addColorStop(0, 'rgba(0,0,0,0.72)'); g.addColorStop(0.65, 'rgba(0,0,0,0.34)'); g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeSleeveTex(palette, title, sub, seed) {
  const S = 512, c = Object.assign(document.createElement('canvas'), { width: S, height: S });
  const ctx = c.getContext('2d');
  ctx.fillStyle = palette[0]; ctx.fillRect(0, 0, S, S);
  ctx.fillStyle = palette[1];
  if (seed % 3 === 0) {
    ctx.beginPath(); ctx.arc(S * 0.56, S * 0.54, 155, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = palette[2]; ctx.fillRect(42, 42, 428, 16);
  } else if (seed % 3 === 1) {
    for (let i = 0; i < 6; i++) ctx.fillRect(44 + i * 74, 130 + (i % 2) * 30, 44, 310);
  } else {
    ctx.beginPath(); ctx.moveTo(0, S); ctx.lineTo(S, 140); ctx.lineTo(S, S); ctx.closePath(); ctx.fill();
  }
  ctx.fillStyle = palette[2]; ctx.font = '800 40px "Helvetica Neue", Arial, sans-serif';
  ctx.fillText(title, 42, 92);
  ctx.font = '600 20px Menlo, Consolas, monospace';
  ctx.fillText(sub, 42, 126);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  return tex;
}

function makeSoftCircleTex() {
  const c = Object.assign(document.createElement("canvas"), { width: 64, height: 64 });
  const ctx = c.getContext("2d"), g = ctx.createRadialGradient(32, 32, 2, 32, 32, 32);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.45, "rgba(255,255,255,0.45)"); g.addColorStop(1, "rgba(255,255,255,0)");
  ctx.fillStyle = g; ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
const softCircleTex = makeSoftCircleTex();
const walnutTex = makeWalnutTex();
const brushedTex = makeBrushedMetalTex();
const vinylTex = makeVinylTex();
const contactTex = makeContactTex();

const mat = (color, roughness = 0.7, metalness = 0) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
const walnutMat = new THREE.MeshStandardMaterial({ map: walnutTex, roughness: 0.44, metalness: 0.04 });
const darkWalnutMat = new THREE.MeshStandardMaterial({ map: walnutTex, color: 0x7b563c, roughness: 0.52, metalness: 0.04 });
const silverMat = new THREE.MeshStandardMaterial({ map: brushedTex, color: 0xd0d4dc, roughness: 0.30, metalness: 0.76 });
const darkMetalMat = mat(0x1e2026, 0.36, 0.72);
const brassMat = mat(0xc79a52, 0.28, 0.85);
const chromeMat = mat(0xe4e8ee, 0.16, 0.94);

function add(geo, material, x, y, z, parent = scene) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z); m.castShadow = m.receiveShadow = true;
  parent.add(m); return m;
}
function addContact(w, d, x, z, opacity = 0.75) {
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, d),
    new THREE.MeshBasicMaterial({ map: contactTex, transparent: true, opacity, depthWrite: false })
  );
  m.rotation.x = -Math.PI / 2; m.position.set(x, 0.0006, z);
  m.userData.noOutline = true; m.userData.kind = 'back';
  scene.add(m); return m;
}

// ---------- ROOM & ACOUSTIC SLAT WALL ----------
// Desk top (y = 0 is the surface)
const desk = add(new RoundedBoxGeometry(2.5, 0.06, 1.1, 4, 0.008), walnutMat, 0, -0.03, 0.02);
desk.userData.kind = 'back';
// Dark floor far below
const floor = add(new THREE.PlaneGeometry(8, 6), mat(0x1a1512, 0.92), 0, -0.76, 0);
floor.rotation.x = -Math.PI / 2; floor.userData.kind = 'back';
// Dark acoustic felt wall backing
const backWall = add(new THREE.PlaneGeometry(5.0, 3.0), mat(0x18161a, 0.95), 0, 0.95, -0.58);
backWall.userData.kind = 'back';
// 42 vertical fluted walnut acoustic wall slats (InstancedMesh)
const slatGeo = new THREE.BoxGeometry(0.032, 2.4, 0.024);
const slats = new THREE.InstancedMesh(slatGeo, darkWalnutMat, 46);
slats.castShadow = slats.receiveShadow = true; slats.userData.kind = 'back';
{
  const m = new THREE.Matrix4();
  for (let i = 0; i < 46; i++) {
    m.makeTranslation(-1.35 + i * 0.06, 0.95, -0.565);
    slats.setMatrixAt(i, m);
  }
}
scene.add(slats);

// Subtle walnut floating shelf on the back wall (top right) for depth
add(new RoundedBoxGeometry(0.85, 0.028, 0.16, 3, 0.004), darkWalnutMat, 0.42, 0.56, -0.49);

// ---------- HERO 1: DIRECT-DRIVE AUDIOPHILE TURNTABLE (left-center) ----------
const tt = new THREE.Group(); tt.name = 'turntable'; tt.position.set(-0.31, 0, 0.04); scene.add(tt);
addContact(0.52, 0.43, -0.31, 0.04, 0.85);

// 4 rubber isolation feet (seated at y = 0)
for (const [fx, fz] of [[-0.18, -0.135], [0.18, -0.135], [-0.18, 0.135], [0.18, 0.135]]) {
  add(new THREE.CylinderGeometry(0.022, 0.024, 0.014, 24), mat(0x151518, 0.8), fx, 0.007, fz, tt);
}
// Chamfered walnut plinth + brushed silver top deck
add(new RoundedBoxGeometry(0.45, 0.056, 0.36, 4, 0.008), walnutMat, 0, 0.042, 0, tt);
add(new RoundedBoxGeometry(0.432, 0.008, 0.342, 3, 0.003), silverMat, 0, 0.072, 0, tt);

// Rotating platter + vinyl assembly
const platterGroup = new THREE.Group(); platterGroup.position.set(-0.042, 0.076, 0.005); tt.add(platterGroup);
// Machined aluminum platter
add(new THREE.CylinderGeometry(0.153, 0.158, 0.020, 64), silverMat, 0, 0.010, 0, platterGroup);
// Strobe dots around platter rim (InstancedMesh)
const dotGeo = new THREE.BoxGeometry(0.0035, 0.004, 0.0035);
const strobeDots = new THREE.InstancedMesh(dotGeo, chromeMat, 72);
{
  const m = new THREE.Matrix4();
  for (let i = 0; i < 72; i++) {
    const ang = (i / 72) * Math.PI * 2;
    m.makeRotationY(-ang);
    m.setPosition(Math.cos(ang) * 0.1565, 0.010, Math.sin(ang) * 0.1565);
    strobeDots.setMatrixAt(i, m);
  }
}
platterGroup.add(strobeDots);

// Rubber mat + 12" Vinyl Record
add(new THREE.CylinderGeometry(0.149, 0.149, 0.003, 64), mat(0x141417, 0.85), 0, 0.0215, 0, platterGroup);
const vinylMat = new THREE.MeshStandardMaterial({ map: vinylTex, roughness: 0.22, metalness: 0.18 });
const vinylDisc = add(new THREE.CylinderGeometry(0.148, 0.148, 0.0025, 64), vinylMat, 0, 0.0245, 0, platterGroup);
// Machined brass center record clamp / weight (LatheGeometry)
const clampPts = [
  new THREE.Vector2(0.001, 0), new THREE.Vector2(0.032, 0), new THREE.Vector2(0.032, 0.012),
  new THREE.Vector2(0.026, 0.020), new THREE.Vector2(0.014, 0.023), new THREE.Vector2(0.012, 0.030), new THREE.Vector2(0.001, 0.030)
];
add(new THREE.LatheGeometry(clampPts, 36), brassMat, 0, 0.0255, 0, platterGroup);

// Turntable Start/Stop button, Pitch fader, and orange strobe lamp
add(new RoundedBoxGeometry(0.044, 0.008, 0.034, 2, 0.002), darkMetalMat, -0.175, 0.078, 0.132, tt);
add(new THREE.BoxGeometry(0.014, 0.004, 0.085), mat(0x141518, 0.6), 0.185, 0.077, 0.095, tt);
add(new THREE.BoxGeometry(0.018, 0.011, 0.014), silverMat, 0.185, 0.083, 0.092, tt);
const strobeLampMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.2, 0.1, 0.05) });
add(new THREE.CylinderGeometry(0.006, 0.008, 0.014, 16), darkMetalMat, -0.178, 0.082, 0.092, tt);
const strobeBulb = new THREE.Mesh(new THREE.SphereGeometry(0.0045, 12, 10), strobeLampMat);
strobeBulb.position.set(-0.172, 0.086, 0.088); tt.add(strobeBulb);

// Tonearm Gimbal Base & Articulated S-Arm
const armBase = new THREE.Group(); armBase.position.set(0.155, 0.076, -0.105); tt.add(armBase);
add(new THREE.CylinderGeometry(0.036, 0.040, 0.014, 32), darkMetalMat, 0, 0.007, 0, armBase);
add(new THREE.CylinderGeometry(0.016, 0.018, 0.032, 24), chromeMat, 0, 0.026, 0, armBase);

const armYaw = new THREE.Group(); armYaw.position.set(0, 0.042, 0); armBase.add(armYaw);
const armPitch = new THREE.Group(); armYaw.add(armPitch);
// Gimbal ring & counterweight
add(new THREE.CylinderGeometry(0.013, 0.013, 0.022, 20), darkMetalMat, 0, 0, 0, armPitch).rotation.z = Math.PI / 2;
add(new THREE.CylinderGeometry(0.014, 0.014, 0.028, 24), brassMat, 0, 0, -0.042, armPitch).rotation.x = Math.PI / 2;
// S-shaped chrome arm tube
const sCurve = new THREE.CatmullRomCurve3([
  V(0, 0, -0.052), V(0, 0, 0.02), V(0.008, 0, 0.10), V(-0.006, 0, 0.175), V(-0.022, -0.002, 0.215)
]);
add(new THREE.TubeGeometry(sCurve, 28, 0.0038, 12, false), chromeMat, 0, 0, 0, armPitch);
// Headshell + cartridge + glowing red stylus indicator
const headshell = new THREE.Group(); headshell.position.set(-0.024, -0.003, 0.222); headshell.rotation.y = -0.34; armPitch.add(headshell);
add(new RoundedBoxGeometry(0.018, 0.008, 0.036, 2, 0.002), darkMetalMat, 0, 0, 0.010, headshell);
add(new THREE.BoxGeometry(0.012, 0.011, 0.018), brassMat, 0, -0.007, 0.014, headshell);
const stylusGlowMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.3, 0.05, 0.05) });
const stylusDot = new THREE.Mesh(new THREE.SphereGeometry(0.0024, 10, 8), stylusGlowMat);
stylusDot.position.set(0, -0.010, 0.023); headshell.add(stylusDot);

// ---------- HERO 2: VINTAGE TUBE AMPLIFIER & DUAL VU METER DECK (right-center) ----------
const amp = new THREE.Group(); amp.name = 'amplifier'; amp.position.set(0.28, 0, -0.07); amp.rotation.y = -0.16; scene.add(amp);
addContact(0.49, 0.36, 0.28, -0.07, 0.85);

// 4 machined aluminum feet
for (const [fx, fz] of [[-0.17, -0.11], [0.17, -0.11], [-0.17, 0.11], [0.17, 0.11]]) {
  add(new THREE.CylinderGeometry(0.018, 0.020, 0.014, 20), darkMetalMat, fx, 0.007, fz, amp);
}
// Chassis + walnut side cheeks + brushed silver faceplate
add(new RoundedBoxGeometry(0.41, 0.135, 0.29, 3, 0.005), darkMetalMat, 0, 0.081, -0.004, amp);
add(new RoundedBoxGeometry(0.022, 0.145, 0.305, 3, 0.005), walnutMat, -0.205, 0.084, 0, amp);
add(new RoundedBoxGeometry(0.022, 0.145, 0.305, 3, 0.005), walnutMat, 0.205, 0.084, 0, amp);
add(new RoundedBoxGeometry(0.392, 0.140, 0.014, 3, 0.003), silverMat, 0, 0.084, 0.146, amp);

// Recessed dark bezel & live 2D CanvasTexture VU Meter + OLED readout
add(new THREE.BoxGeometry(0.356, 0.074, 0.006), mat(0x0c0d10, 0.4), 0, 0.104, 0.152, amp);
const vuCanvas = Object.assign(document.createElement('canvas'), { width: 1024, height: 224 });
const vctx = vuCanvas.getContext('2d');
const vuTex = new THREE.CanvasTexture(vuCanvas); vuTex.colorSpace = THREE.SRGBColorSpace; vuTex.anisotropy = 8;
const vuMat = new THREE.MeshBasicMaterial({ map: vuTex, color: new THREE.Color(1.55, 1.55, 1.55) });
const vuScreen = new THREE.Mesh(new THREE.PlaneGeometry(0.344, 0.066), vuMat);
vuScreen.position.set(0, 0.104, 0.1562); amp.add(vuScreen);

// Knurled Volume & Tone knobs on lower faceplate
for (const [kx, kr] of [[-0.085, 0.014], [-0.032, 0.014], [0.022, 0.014], [0.128, 0.021]]) {
  const k = add(new THREE.CylinderGeometry(kr, kr * 1.04, 0.022, 32), silverMat, kx, 0.042, 0.161, amp);
  k.rotation.x = Math.PI / 2;
  add(new THREE.BoxGeometry(0.0025, kr * 0.65, 0.003), darkMetalMat, kx, 0.042 + kr * 0.35, 0.172, amp);
}
// Power Toggle Switch (flips DOWN at t = 0.15s) + Emerald Power LED
add(new THREE.CylinderGeometry(0.008, 0.008, 0.006, 16), chromeMat, -0.155, 0.042, 0.155, amp).rotation.x = Math.PI / 2;
const powerToggle = new THREE.Group(); powerToggle.position.set(-0.155, 0.042, 0.157); amp.add(powerToggle);
const toggleBat = add(new THREE.CylinderGeometry(0.0025, 0.0038, 0.020, 12), chromeMat, 0, 0, 0.010, powerToggle);
toggleBat.rotation.x = Math.PI / 2;
const powerLedMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.05, 0.12, 0.08) });
const powerLed = new THREE.Mesh(new THREE.SphereGeometry(0.0042, 12, 10), powerLedMat);
powerLed.position.set(-0.125, 0.042, 0.155); amp.add(powerLed);

// Transformer housing block at rear of amp top
add(new RoundedBoxGeometry(0.35, 0.072, 0.105, 3, 0.006), mat(0x16181e, 0.42, 0.65), 0, 0.184, -0.078, amp);
add(new THREE.BoxGeometry(0.09, 0.014, 0.002), brassMat, 0, 0.188, -0.024, amp);

// 4 Glass Vacuum Tubes on top deck (LatheGeometry glass + internal glowing HDR filaments)
const tubeGlassPts = [
  new THREE.Vector2(0.016, 0), new THREE.Vector2(0.017, 0.048),
  new THREE.Vector2(0.014, 0.062), new THREE.Vector2(0.005, 0.072), new THREE.Vector2(0.002, 0.078), new THREE.Vector2(0.0, 0.078)
];
const tubeGlassGeo = new THREE.LatheGeometry(tubeGlassPts, 28);
const tubeGlassMat = new THREE.MeshStandardMaterial({
  color: 0xdde6f2, roughness: 0.08, metalness: 0.15, transparent: true, opacity: 0.22, depthWrite: false
});
const tubeFilaments = [];
for (let i = 0; i < 4; i++) {
  const tx = -0.126 + i * 0.084, tz = 0.046;
  // Ceramic socket & brass collar
  add(new THREE.CylinderGeometry(0.021, 0.022, 0.012, 24), brassMat, tx, 0.154, tz, amp);
  add(new THREE.CylinderGeometry(0.017, 0.018, 0.008, 24), mat(0x1d1c20, 0.5), tx, 0.162, tz, amp);
  // Dark inner anode plate
  add(new THREE.CylinderGeometry(0.009, 0.009, 0.042, 16), mat(0x282930, 0.55, 0.6), tx, 0.188, tz, amp);
  // Glowing tungsten filament core (above & below anode for authentic warm tube glow)
  const fMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.08, 0.03, 0.01) });
  const filTop = new THREE.Mesh(new THREE.CylinderGeometry(0.0038, 0.0038, 0.052, 12), fMat);
  filTop.position.set(tx, 0.193, tz); amp.add(filTop);
  const filHalo = new THREE.Mesh(new THREE.SphereGeometry(0.0075, 14, 10), fMat);
  filHalo.position.set(tx, 0.214, tz); amp.add(filHalo);
  // Outer glass envelope
  const glass = new THREE.Mesh(tubeGlassGeo, tubeGlassMat);
  glass.position.set(tx, 0.165, tz); glass.userData.noOutline = true; amp.add(glass);
  tubeFilaments.push(fMat);
}

// ---------- HERO 3: STEAMING ESPRESSO CUP & SAUCER (center foreground) ----------
const cupGroup = new THREE.Group(); cupGroup.name = 'espresso'; cupGroup.position.set(0.02, 0, 0.26); scene.add(cupGroup);
addContact(0.16, 0.16, 0.02, 0.26, 0.7);
const ceramicMat = mat(0x242a32, 0.26, 0.05);
const saucerPts = [
  new THREE.Vector2(0.001, 0), new THREE.Vector2(0.038, 0), new THREE.Vector2(0.062, 0.010),
  new THREE.Vector2(0.064, 0.013), new THREE.Vector2(0.036, 0.006), new THREE.Vector2(0.001, 0.006)
];
add(new THREE.LatheGeometry(saucerPts, 36), ceramicMat, 0, 0.001, 0, cupGroup);
const cupPts = [
  new THREE.Vector2(0.001, 0.007), new THREE.Vector2(0.024, 0.007), new THREE.Vector2(0.033, 0.034),
  new THREE.Vector2(0.036, 0.062), new THREE.Vector2(0.033, 0.062), new THREE.Vector2(0.029, 0.015), new THREE.Vector2(0.001, 0.015)
];
const cupMesh = add(new THREE.LatheGeometry(cupPts, 36), ceramicMat, 0, 0, 0, cupGroup);
cupMesh.userData.heat = 0.9;
const handle = add(new THREE.TorusGeometry(0.016, 0.0042, 12, 24, Math.PI * 1.1), ceramicMat, 0.035, 0.038, 0, cupGroup);
handle.rotation.z = -Math.PI / 2;
// Rich espresso crema surface
add(new THREE.CylinderGeometry(0.031, 0.031, 0.002, 28), mat(0x523018, 0.22), 0, 0.052, 0, cupGroup);
// Deterministic steam wisps
const STEAM = 44, steamPos = new Float32Array(STEAM * 3), steamGeo = new THREE.BufferGeometry();
steamGeo.setAttribute('position', new THREE.BufferAttribute(steamPos, 3));
const steam = new THREE.Points(steamGeo, new THREE.PointsMaterial({
  map: softCircleTex, color: new THREE.Color(0.95, 0.86, 0.76), size: 0.036, transparent: true, opacity: 0.075, blending: THREE.AdditiveBlending, depthWrite: false
}));
cupGroup.add(steam);

// ---------- HERO 4: ARTICULATED BRUSHED-BRASS ARCHITECT'S DESK LAMP (right) ----------
function rod(a, b, r, material, parent) {
  const d = b.clone().sub(a), m = add(new THREE.CylinderGeometry(r, r, d.length(), 14), material, 0, 0, 0, parent);
  m.position.copy(a).lerp(b, 0.5); m.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); return m;
}
const lamp = new THREE.Group(); lamp.name = 'lamp'; lamp.position.set(0.75, 0, -0.22); scene.add(lamp);
addContact(0.20, 0.20, 0.75, -0.22, 0.78);
add(new THREE.CylinderGeometry(0.072, 0.084, 0.022, 36), brassMat, 0, 0.011, 0, lamp);
const L_ELBOW = V(0.06, 0.30, -0.02), L_HEAD = V(-0.18, 0.47, 0.13);
rod(V(0, 0.022, 0), L_ELBOW, 0.007, brassMat, lamp);
rod(L_ELBOW, L_HEAD, 0.0065, brassMat, lamp);
add(new THREE.SphereGeometry(0.013, 16, 12), darkMetalMat, L_ELBOW.x, L_ELBOW.y, L_ELBOW.z, lamp);
const shadePts = [
  new THREE.Vector2(0.012, 0.06), new THREE.Vector2(0.026, 0.048),
  new THREE.Vector2(0.058, 0.014), new THREE.Vector2(0.072, -0.022)
];
const shadeMat = new THREE.MeshStandardMaterial({ color: 0xc79a52, roughness: 0.28, metalness: 0.85, side: THREE.DoubleSide });
const lampHead = add(new THREE.LatheGeometry(shadePts, 36), shadeMat, L_HEAD.x, L_HEAD.y, L_HEAD.z, lamp);
lampHead.rotation.set(-0.32, 0, -0.62);
const bulbMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.2, 0.16, 0.12) });
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.019, 16, 12), bulbMat);
bulb.position.set(0, -0.006, 0); lampHead.add(bulb);

// ---------- HERO 5: LEANING VINYL RECORD SLEEVES IN BRASS RACK (left) ----------
const rack = new THREE.Group(); rack.name = 'vinyl_rack'; rack.position.set(-0.77, 0, -0.14); rack.rotation.y = 0.28; scene.add(rack);
addContact(0.32, 0.34, -0.77, -0.14, 0.72);
add(new RoundedBoxGeometry(0.24, 0.010, 0.28, 2, 0.003), darkMetalMat, 0, 0.005, 0, rack);
for (const rx of [-0.105, 0.105]) {
  rod(V(rx, 0.01, -0.12), V(rx, 0.18, -0.12), 0.004, brassMat, rack);
  rod(V(rx, 0.01, 0.12), V(rx, 0.18, 0.12), 0.004, brassMat, rack);
  rod(V(rx, 0.18, -0.12), V(rx, 0.18, 0.12), 0.004, brassMat, rack);
}
const sleevePalettes = [
  [['#1d3540', '#e07a38', '#f2e8d5'], 'MIDNIGHT', 'QUARTET · 1974'],
  [['#2a1e24', '#d4a24c', '#efe5d6'], 'NOCTURNE', 'BLUE SESSION'],
  [['#e7dfd0', '#c4492d', '#1c1b1d'], 'SOLSTICE', 'ANALOG VOL. II'],
  [['#16222c', '#5b9aa0', '#f0e6d2'], 'DRIFT', 'LATE TAPE'],
  [['#3b241c', '#d97b3e', '#f4ebd9'], 'SIDE A', 'NIGHTFALL'],
];
for (let i = 0; i < sleevePalettes.length; i++) {
  const [pal, title, sub] = sleevePalettes[i];
  const sTex = makeSleeveTex(pal, title, sub, i);
  const sMat = [
    mat(pal[0], 0.75), mat(pal[0], 0.75), mat(pal[0], 0.75), mat(pal[0], 0.75),
    new THREE.MeshStandardMaterial({ map: sTex, roughness: 0.62 }),
    mat(pal[0], 0.75)
  ];
  const sl = add(new THREE.BoxGeometry(0.312, 0.312, 0.005), sMat, -0.055 + i * 0.026, 0.166, 0, rack);
  sl.rotation.y = Math.PI / 2 - 0.12;
  sl.rotation.z = -0.09;
}

// ---------- VENETIAN BLINDS (out-of-frame light shaper) ----------
const SUN_POS = V(-3.1, 2.05, 1.55), SUN_AT = V(0.05, 0.25, -0.58);
const blinds = new THREE.Group(); blinds.position.copy(SUN_AT).lerp(SUN_POS, 0.48); blinds.lookAt(SUN_AT); scene.add(blinds);
for (let i = 0; i < 16; i++) {
  const s = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.044, 0.01), mat(0xffffff));
  s.position.y = (i - 7.5) * 0.092; s.castShadow = true; blinds.add(s);
}

// ---------- DRIFTING GOLDEN DUST MOTES (320 deterministic points) ----------
const DUST = 320, dustPos = new Float32Array(DUST * 3), dustGeo = new THREE.BufferGeometry();
dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
  map: softCircleTex, color: new THREE.Color(1.85, 1.32, 0.80), size: 0.0055, transparent: true, opacity: 0.65, blending: THREE.AdditiveBlending, depthWrite: false
}));
scene.add(dust);

// ---------- LIGHTS ----------
// Warm golden streetlamp / late-sunset key through Venetian blinds
const sun = new THREE.DirectionalLight(0xffb974, 5.8); sun.target.position.copy(SUN_AT); scene.add(sun, sun.target);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -2.0, right: 2.0, top: 2.0, bottom: -2.0, near: 0.5, far: 9 });
sun.shadow.bias = -0.00045;

// Cool midnight indigo sky fill (cosine-weighted per sub-frame -> soft contact AO)
const sky = new THREE.DirectionalLight(0x7395e8, 0.52); sky.target.position.set(0, 0.2, 0); scene.add(sky, sky.target);
sky.castShadow = true; sky.shadow.mapSize.set(1024, 1024);
Object.assign(sky.shadow.camera, { left: -1.8, right: 1.8, top: 1.8, bottom: -1.8, near: 0.5, far: 10 });
sky.shadow.bias = -0.0006;

// Practical desk lamp spotlight
const lampLight = new THREE.SpotLight(0xffad5e, 0, 3.2, 0.78, 0.62, 2); scene.add(lampLight, lampLight.target);
lampLight.castShadow = true; lampLight.shadow.mapSize.set(1024, 1024); lampLight.shadow.bias = -0.0005;

// Practical warm glow emitted by the 4 vacuum tubes onto the brushed silver chassis
const tubeLight = new THREE.PointLight(0xff842b, 0, 0.9, 2);
tubeLight.position.set(0.28, 0.24, -0.02); scene.add(tubeLight);

// Minimal ambient so shadows stay deep and moody
scene.add(new THREE.AmbientLight(0x232535, 0.13));

// ---------- LIVE 2D CANVAS: DUAL ANALOG VU METERS + OLED DECK READOUT ----------
function drawVU(t) {
  const c = vctx;
  const power = smooth(seg(t, 0.22, 0.55));
  const playing = smooth(seg(t, 4.08, 4.35));

  // Background recessed panel
  c.fillStyle = '#09090c'; c.fillRect(0, 0, 1024, 224);

  // Helper to draw one backlit amber VU meter
  function meter(x, label, level) {
    const w = 310, h = 176, y = 24;
    const grad = c.createRadialGradient(x + w / 2, y + h * 0.85, 15, x + w / 2, y + h * 0.5, 220);
    const b = 0.08 + 0.92 * power;
    grad.addColorStop(0, `rgba(${Math.floor(255 * b)},${Math.floor(196 * b)},${Math.floor(108 * b)},1)`);
    grad.addColorStop(1, `rgba(${Math.floor(175 * b)},${Math.floor(96 * b)},${Math.floor(34 * b)},1)`);
    c.fillStyle = grad; c.fillRect(x, y, w, h);
    c.strokeStyle = '#181410'; c.lineWidth = 4; c.strokeRect(x, y, w, h);

    // Curved dB arc
    const cx = x + w / 2, cy = y + h + 26, R = 148;
    c.strokeStyle = '#1c120a'; c.lineWidth = 3;
    c.beginPath(); c.arc(cx, cy, R, -Math.PI * 0.77, -Math.PI * 0.36); c.stroke();
    c.strokeStyle = '#b91f16'; c.lineWidth = 5;
    c.beginPath(); c.arc(cx, cy, R, -Math.PI * 0.36, -Math.PI * 0.23); c.stroke();

    // Tick marks
    for (let i = 0; i <= 10; i++) {
      const ang = lerp(-Math.PI * 0.77, -Math.PI * 0.23, i / 10);
      c.strokeStyle = i >= 8 ? '#b91f16' : '#1c120a'; c.lineWidth = i % 2 === 0 ? 3 : 1.5;
      c.beginPath();
      c.moveTo(cx + Math.cos(ang) * (R - 10), cy + Math.sin(ang) * (R - 10));
      c.lineTo(cx + Math.cos(ang) * (R + 8), cy + Math.sin(ang) * (R + 8));
      c.stroke();
    }
    c.fillStyle = '#24140a'; c.font = '800 22px Menlo, Consolas, monospace'; c.textAlign = 'center';
    c.fillText('VU ' + label, cx, y + 114);

    // Animated needle
    const nAng = lerp(-Math.PI * 0.76, -Math.PI * 0.24, clamp(level, 0, 1));
    c.strokeStyle = '#140c08'; c.lineWidth = 4.5;
    c.beginPath(); c.moveTo(cx, cy);
    c.lineTo(cx + Math.cos(nAng) * (R + 12), cy + Math.sin(nAng) * (R + 12));
    c.stroke();
  }

  // Deterministic musical groove for L & R VU needles once stylus drops at t=4.1s
  const beat = t * 2.1;
  const grooveL = playing * (0.48 + 0.22 * Math.sin(beat * Math.PI) + 0.14 * Math.sin(beat * 2.7 + 0.5) + 0.10 * Math.cos(beat * 5.3));
  const grooveR = playing * (0.46 + 0.20 * Math.sin(beat * Math.PI + 0.4) + 0.16 * Math.cos(beat * 3.1) + 0.10 * Math.sin(beat * 4.9 + 1.1));
  // Small needle jump on power-on
  const powerKick = 0.22 * Math.exp(-((t - 0.35) ** 2) / 0.015);
  meter(22, 'L', powerKick + grooveL);
  meter(692, 'R', powerKick * 0.9 + grooveR);

  // Center OLED status display
  c.fillStyle = '#0c1114'; c.fillRect(354, 24, 316, 176);
  c.strokeStyle = '#242b33'; c.lineWidth = 2; c.strokeRect(354, 24, 316, 176);
  if (power > 0.05) {
    c.globalAlpha = power;
    c.textAlign = 'center';
    const isFinal = t > 14.5;
    c.fillStyle = '#ffbe72';
    c.font = '700 24px Menlo, Consolas, monospace';
    c.fillText(t < 1.5 ? 'WARMING TUBES' : isFinal ? 'SIDE A' : 'ANALOG NIGHT', 512, 76);

    c.fillStyle = t >= 4.1 ? '#7ef0b5' : '#d6a46a';
    c.font = '800 30px Menlo, Consolas, monospace';
    const statusText = t < 4.1 ? 'STANDBY' : isFinal ? 'NIGHTFALL' : '33 1/3 RPM';
    c.fillText(statusText, 512, 126);

    // Live track timer once stylus drops
    const elap = Math.max(0, t - 4.1);
    const sec = Math.floor(elap).toString().padStart(2, '0');
    const ms = Math.floor((elap % 1) * 10).toString();
    c.fillStyle = '#8fa3b0'; c.font = '600 20px Menlo, Consolas, monospace';
    c.fillText(t >= 4.1 ? `PLAY  00:${sec}.${ms}` : 'PHONO · LINE 1', 512, 168);
    c.globalAlpha = 1;
  }
  vuTex.needsUpdate = true;
}

// ---------- PURE FUNCTION ANIMATION: pose(t) ----------
const lampOn = (t) => (t < 0.20 ? 0 : t < 0.34 ? (Math.floor(t * 55) % 2) * 0.65 : t < 0.42 ? 0.22 : smooth(seg(t, 0.42, 0.62)));

function pose(t) {
  // 1. Desk lamp flicker ON at t = 0.20s + subtle anticipation dip
  const on = lampOn(t);
  lampLight.intensity = 6.8 * on;
  bulbMat.color.setRGB(0.2 + 5.8 * on, 0.16 + 4.3 * on, 0.12 + 2.4 * on);
  const lampDip = -0.025 * Math.exp(-((t - 0.18) ** 2) / 0.004) + 0.012 * spring(t, 0.25, 5, 8);
  lampHead.rotation.z = -0.62 + lampDip;

  // 2. Power toggle flips DOWN at t = 0.15s + emerald LED turns on
  const sw = backOut(seg(t, 0.12, 0.26));
  powerToggle.rotation.x = lerp(-0.38, 0.38, sw);
  const led = smooth(seg(t, 0.20, 0.32));
  powerLedMat.color.setRGB(0.05 + 0.25 * led, 0.12 + 2.6 * led, 0.08 + 1.2 * led);

  // 3. Four vacuum tubes ignite in staggered warm-amber wave (0.35s -> 1.25s)
  let tubeSum = 0;
  for (let i = 0; i < 4; i++) {
    const start = 0.35 + i * 0.22;
    const warm = easeOut(seg(t, start, start + 0.65));
    const pulse = 1.0 + 0.03 * Math.sin(t * (2.4 + i * 0.3) + i);
    const k = warm * pulse;
    tubeSum += k;
    tubeFilaments[i].color.setRGB(0.08 + 3.8 * k, 0.03 + 1.18 * k, 0.01 + 0.18 * k);
  }
  tubeLight.intensity = 0.32 * tubeSum;

  // 4. Turntable platter spins up (0.5s -> 1.8s) to 33 1/3 RPM (3.49 rad/s)
  const spinRamp = easeInOut(seg(t, 0.5, 1.8));
  const spinAngle = (t <= 0.5) ? 0 : (t < 1.8 ? (t - 0.5) * 1.75 * spinRamp : 1.1375 + (t - 1.8) * 3.49);
  platterGroup.rotation.y = -spinAngle;
  strobeLampMat.color.setRGB(0.2 + 3.2 * spinRamp, 0.1 + 1.1 * spinRamp, 0.05 + 0.18 * spinRamp);

  // 5. Tonearm choreography: anticipation -> lift (1.6s) -> swing over vinyl (2.2-3.5s) -> drop & damped spring settle (3.6-4.1s)
  const liftUp = easeOut(seg(t, 1.55, 2.05));
  const dropDown = easeInOut(seg(t, 3.58, 4.08));
  const dropSettle = 0.014 * spring(t, 4.08, 8, 12);
  const armElev = 0.11 * liftUp * (1 - dropDown) + dropSettle;
  armPitch.rotation.x = -armElev;

  const swing = easeInOut(seg(t, 2.15, 3.52));
  const trackDrift = t > 4.1 ? (t - 4.1) * 0.0045 : 0; // slowly tracks inward along groove
  armYaw.rotation.y = lerp(0.02, -0.44, swing) - trackDrift;
  const styl = smooth(seg(t, 4.05, 4.20));
  stylusGlowMat.color.setRGB(0.3 + 2.8 * styl, 0.05 + 0.25 * styl, 0.05 + 0.15 * styl);

  // 6. Espresso steam wisps rising deterministically
  for (let i = 0; i < STEAM; i++) {
    const cycle = (t * (0.28 + 0.14 * hash(i + 7)) + hash(i + 19)) % 1;
    const ang = hash(i + 31) * Math.PI * 2;
    const rad = (0.008 + 0.016 * cycle) * hash(i + 43);
    steamPos[i * 3] = Math.cos(ang + t * 0.8) * rad + 0.008 * Math.sin(t * 1.3 + i);
    steamPos[i * 3 + 1] = 0.058 + cycle * 0.16;
    steamPos[i * 3 + 2] = Math.sin(ang + t * 0.8) * rad;
  }
  steamGeo.attributes.position.needsUpdate = true;

  // 7. 320 drifting golden dust motes (12-34 mm/s, 1/3 sinking)
  for (let i = 0; i < DUST; i++) {
    const a = hash(i) * 6.28, s = 0.16 + 0.22 * hash(i + 99);
    dustPos[i * 3] = -0.95 + 1.9 * hash(i + 1) + 0.032 * Math.sin(t * s + a);
    const dir = hash(i + 5) < 0.33 ? -1 : 1;
    const rawY = 0.06 + 0.95 * hash(i + 2) + dir * t * 0.022 * (0.55 + hash(i + 3));
    dustPos[i * 3 + 1] = 0.04 + ((rawY % 0.96) + 0.96) % 0.96;
    dustPos[i * 3 + 2] = -0.48 + 0.92 * hash(i + 4) + 0.028 * Math.cos(t * s * 0.8 + a);
  }
  dustGeo.attributes.position.needsUpdate = true;
}

// ---------- CAMERA: ONE 38° lens, 3 seamless Bezier rails, smooth rack focus ----------
const camera = new THREE.PerspectiveCamera(38, W / H, 0.02, 30);

// Shot 1 (0.0–6.5s): Low curved dolly-orbit from right-front across tube amp toward turntable
const RAIL1 = new THREE.CubicBezierCurve3(V(0.72, 0.31, 0.74), V(0.46, 0.33, 0.82), V(0.14, 0.36, 0.78), V(-0.14, 0.33, 0.68));
const LOOK1_A = V(0.24, 0.14, -0.04), LOOK1_B = V(-0.26, 0.10, 0.05);
const FOC1_A = V(0.28, 0.16, 0.02), FOC1_B = V(-0.31, 0.10, 0.05);

// Shot 2 (6.5–13.5s): Seamless low macro glide across walnut desk (vinyl -> espresso -> glowing tubes & VU)
const RAIL2 = new THREE.CubicBezierCurve3(V(-0.14, 0.33, 0.68), V(-0.34, 0.24, 0.56), V(0.18, 0.21, 0.58), V(0.48, 0.25, 0.58));
const LOOK2_A = V(-0.26, 0.10, 0.05), LOOK2_B = V(0.24, 0.14, -0.02);
const FOC2_A = V(-0.31, 0.10, 0.05), FOC2_B = V(0.28, 0.14, 0.05);

// Shot 3 (13.5–20.0s): Sweeping 3/4 establishing crane-back reveal -> gentle final push settle
const RAIL3 = new THREE.CubicBezierCurve3(V(0.48, 0.25, 0.58), V(0.68, 0.42, 1.08), V(0.32, 0.54, 1.46), V(0.06, 0.43, 1.24));
const LOOK3_A = V(0.24, 0.14, -0.02), LOOK3_B = V(-0.04, 0.14, -0.04);
const FOC3_A = V(0.28, 0.14, 0.05), FOC3_B = V(0.02, 0.13, 0.02);

const eye = V(0, 0, 0), look = V(0, 0, 0), foc = V(0, 0, 0), right = V(0, 0, 0), up = V(0, 0, 0);

function shoot(t, k, n) {
  let lens = 0.0065;
  if (t < 6.5) {
    const p = easeInOut(seg(t, 0.0, 6.5));
    RAIL1.getPoint(p, eye); look.copy(LOOK1_A).lerp(LOOK1_B, p); foc.copy(FOC1_A).lerp(FOC1_B, p);
    lens = lerp(0.007, 0.006, p);
  } else if (t < 13.5) {
    const p = easeInOut(seg(t, 6.5, 13.5));
    RAIL2.getPoint(p, eye); look.copy(LOOK2_A).lerp(LOOK2_B, p); foc.copy(FOC2_A).lerp(FOC2_B, p);
    lens = 0.0075;
  } else {
    const p = easeInOut(seg(t, 13.5, 19.6));
    RAIL3.getPoint(p, eye); look.copy(LOOK3_A).lerp(LOOK3_B, p); foc.copy(FOC3_A).lerp(FOC3_B, p);
    lens = lerp(0.0075, 0.0045, p);
  }
  camera.position.copy(eye); camera.up.set(0, 1, 0); camera.lookAt(look);
  camera.updateMatrixWorld(); camera.updateProjectionMatrix();
  if (n === 1) return;

  const F = Math.max(0.25, eye.distanceTo(foc));
  const a = Math.sqrt(halton(k + 1, 2)) * lens, b = halton(k + 1, 3) * Math.PI * 2;
  const lx = Math.cos(b) * a, ly = Math.sin(b) * a;
  right.setFromMatrixColumn(camera.matrixWorld, 0); up.setFromMatrixColumn(camera.matrixWorld, 1);
  camera.position.addScaledVector(right, lx).addScaledVector(up, ly); camera.updateMatrixWorld();
  const e = camera.projectionMatrix.elements, jx = halton(k + 1, 5) - 0.5, jy = halton(k + 1, 7) - 0.5;
  e[8] += -e[0] * lx / F + 2 * jx / W; e[9] += -e[5] * ly / F + 2 * jy / H;
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
}

function jitterLights(k, n) {
  const s = n > 1 ? 0.16 : 0;
  sun.position.set(SUN_POS.x + (halton(k + 1, 11) - 0.5) * s, SUN_POS.y + (halton(k + 1, 13) - 0.5) * s, SUN_POS.z + (halton(k + 1, 17) - 0.5) * s);
  const h1 = n > 1 ? halton(k + 1, 19) : 0.5, h2 = n > 1 ? halton(k + 1, 23) : 0.3, phi = h2 * Math.PI * 2;
  const c = Math.sqrt(h1), r = Math.sqrt(1 - h1);
  sky.position.set(Math.cos(phi) * r * 4, c * 4 + 0.3, Math.sin(phi) * r * 4 + 1.0);
  bulb.getWorldPosition(lampLight.position);
  const j = n > 1 ? 0.022 : 0;
  lampLight.position.x += (halton(k + 1, 29) - 0.5) * j; lampLight.position.z += (halton(k + 1, 31) - 0.5) * j;
  lampLight.target.position.set(0.22, 0.05, 0.04);
}

// ---------- SUBTLE CINEMATIC TITLE OVERLAY (empty during action, clean title fade at 16.5-19.2s) ----------
const capCanvas = Object.assign(document.createElement('canvas'), { width: W, height: H }), cg = capCanvas.getContext('2d');
const capTex = new THREE.CanvasTexture(capCanvas); capTex.colorSpace = THREE.SRGBColorSpace;
function drawCaption(t) {
  cg.clearRect(0, 0, W, H);
  const alpha = smooth(seg(t, 16.4, 17.2)) * (1 - smooth(seg(t, 18.8, 19.4)));
  if (alpha > 0.005) {
    cg.globalAlpha = alpha;
    cg.textAlign = 'center'; cg.textBaseline = 'middle';
    cg.shadowColor = 'rgba(0,0,0,0.75)'; cg.shadowBlur = 18;
    cg.fillStyle = '#f7ead7';
    cg.font = '700 44px "Helvetica Neue", Arial, sans-serif';
    cg.fillText('A N A L O G   N I G H T', W / 2, 956);
    cg.fillStyle = '#e5a463';
    cg.font = '600 18px Menlo, Consolas, monospace';
    cg.fillText('SIDE A  ·  EVERY FRAME IN CODE', W / 2, 1002);
    cg.globalAlpha = 1; cg.shadowBlur = 0;
  }
  capTex.needsUpdate = true;
}

// ---------- POST: accumulate sub-frames -> bloom -> ACES film grade ----------
const vert = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const addPass = new FullScreenQuad(new THREE.ShaderMaterial({
  uniforms: { tex: { value: null }, w: { value: 1 } }, vertexShader: vert,
  fragmentShader: 'uniform sampler2D tex; uniform float w; varying vec2 vUv; void main() { gl_FragColor = vec4(texture2D(tex, vUv).rgb * w, 1.0); }',
  blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation,
  depthTest: false, depthWrite: false, transparent: true
}));
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), 0.22, 0.45, 0.92);
const grade = new FullScreenQuad(new THREE.ShaderMaterial({
  uniforms: { tex: { value: accum.texture }, cap: { value: capTex }, seed: { value: 0 }, exposure: { value: 1 }, graphic: { value: 0 } },
  vertexShader: vert,
  fragmentShader: `uniform sampler2D tex, cap; uniform float seed, exposure, graphic; varying vec2 vUv;
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
    vec3 aces(vec3 x) { return clamp(x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
    vec3 srgb(vec3 c) { return mix(c * 12.92, 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
    void main() {
      vec2 d = vUv - 0.5; float ca = dot(d, d) * 0.008;
      vec3 c = vec3(texture2D(tex, vUv + d * ca).r, texture2D(tex, vUv).g, texture2D(tex, vUv - d * ca).b) * exposure;
      c = mix(aces(c), c / max(1.0, max(c.r, max(c.g, c.b))), graphic);
      c *= mix(1.0, 0.58, smoothstep(0.35, 0.95, length(d * vec2(1.0, 0.8)) * 1.45));
      c = srgb(c);
      c += (h(vUv * 1000.0) - 0.5) * 0.028 * (1.0 - 0.55 * dot(c, vec3(0.33)));
      vec4 k = texture2D(cap, vUv); c = c * (1.0 - k.a) + k.rgb;
      gl_FragColor = vec4(c, 1.0); }`,
  depthTest: false, depthWrite: false
}));

const MIX = { turntable: 'blueprint', amplifier: 'chrome', espresso: 'paper' };
setStyle(new URLSearchParams(location.search).get('style') || 'lit',
  { scene, key: sun, fill: sky, bloom, renderer, grade: grade.material.uniforms, neonAt: V(0.50, 0.44, -0.54), mix: MIX });

export function renderAt(t, n = 1) {
  drawVU(t); drawCaption(t);
  renderer.setRenderTarget(accum); renderer.setClearColor(0x000000, 1); renderer.clear();
  for (let k = 0; k < n; k++) {
    const ts = n === 1 ? t : t + ((k + 0.5) / n - 0.5) * SHUTTER;
    pose(ts); shoot(ts, k, n); jitterLights(k, n);
    renderer.setRenderTarget(rt); renderer.render(scene, camera);
    addPass.material.uniforms.tex.value = rt.texture; addPass.material.uniforms.w.value = 1 / n;
    renderer.setRenderTarget(accum); renderer.autoClear = false; addPass.render(renderer); renderer.autoClear = true;
  }
  bloom.render(renderer, accum, accum, 0, false);
  grade.material.uniforms.seed.value = (t * 30) % 97;
  grade.material.uniforms.exposure.value = 0.96 * smooth(seg(t, 0, 0.35)) * (1 - smooth(seg(t, total - 0.55, total)));
  renderer.setRenderTarget(null); grade.render(renderer);
}
window.renderAt = renderAt; window.total = total;
