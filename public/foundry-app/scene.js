// Agent Foundry scene: a furnished cutaway building with contact shading, soft sun, lamps and pneumatic lines.
import * as T from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { MODELS, M, makeMaterials, FLOORS, plaster, paint, lit, std, kit, reseed, rnd, ART } from "./models.js";

const RW = 17.6, RD = 13.4, WALL = 5.4, V = (x, y, z) => new T.Vector3(x, y, z);
let ren, comp, ao, scene, cam, sun, hemi, el, opts, dark = false, dirty = true, still = false, tone = {}, shell, ground, hour = 15.5, lamps = [], skyMat, bulbMat;
const meshes = new Map(), pads = new Map(), made = new Map(), pick = [], anims = [], lines = [];
const rig = { t: V(0, 1, 0), th: 0.52, ph: 0.9, r: 120, fov: 20, want: null };
const spot = (room, seq) => { const c = Math.floor(seq / 2), r = seq % 2, dx = -6.35 + c * 4.23; return V(room.x + (room.flip ? -dx : dx), 0.5, room.z + (r ? 3.55 : -3.1)); };
const mesh = (geo, mat, x, y, z, p) => { const m = new T.Mesh(geo, mat); m.position.set(x, y, z); m.receiveShadow = true; p.add(m); return m; };
const LED = { wired: "ledG", built: "ledB", part: "ledA", none: "ledR", new: "violet" };

function dockOf(k, state, color) {
  k.box(M.char, 3.72, 0.1, 3.3, 0, 0.05, 0, { r: 0.05 }); k.box(k.pad = state === "none" ? std("#6f8fd0") : std(new T.Color(color).lerp(new T.Color(dark ? "#dfe5f1" : "#f4ecdc"), 0.5), { roughness: 0.8 }), 3.6, 0.1, 3.18, 0, 0.1, 0, { r: 0.05 });
  if (state === "none") k.art(ART.plan, 3.5, 3.08, 0, 0.153, 0, { rx: -Math.PI / 2, px: 768 });
  k.box(M.steel, 3.0, 0.05, 0.1, 0, 0.13, 1.6, { r: 0.02 }); k.box(M[LED[state]], 1.5, 0.05, 0.05, 0, 0.14, 1.655, { r: 0.02 }); for (const s of [-1, 1]) for (const z of [-1, 1]) k.cyl(M.brass, 0.06, 0.06, 0.04, s * 1.68, 0.16, z * 1.46, { s: 12 });
  if (state === "part") for (const s of [-1, 1]) { k.box(M.black, 0.36, 0.04, 0.36, s * 1.55, 0.17, 1.35); k.put(M.terra, new T.ConeGeometry(0.13, 0.44, 20), s * 1.55, 0.4, 1.35); k.cyl(M.white, 0.078, 0.098, 0.09, s * 1.55, 0.42, 1.35); }
}
function build(b) {
  const room = ROOMS.find(r => r.id === b.room), key = b.id + b.shape + b.state + (b.kind || ""); if (made.has(key)) return made.get(key);
  reseed(b.id.length * 97 + b.id.charCodeAt(0) * 13 + 5); const g = new T.Group(), d = kit(); dockOf(d, b.state, room.color); g.add(d.done()); g.userData.pad = d.pad; g.userData.tone = d.pad.color.clone(); g.userData.state = b.state;
  const k = kit(b.state === "none" ? m => (m.transparent ? m : M.clay) : null); shapeOf(b)(k); const body = k.done(); body.position.y = 0.15; g.add(body);
  const ring = new T.Mesh(new T.TorusGeometry(2.5, 0.055, 10, 90), lit("#f0502c", 0.9)); ring.rotation.x = Math.PI / 2; ring.position.y = 0.06; ring.visible = false; g.add(ring); g.userData.ring = ring;
  g.traverse(o => { if (o.isMesh) o.userData.block = b.id; }); g.scale.setScalar(1.07); made.set(key, g); return g;
}
const shapeOf = b => k => (b.shape === "bot" ? ({ worker: MODELS.worker, expert: MODELS.expert, checker: MODELS.checker }[b.id] || (q => MODELS.checker(q, M.mustard)))(k) : MODELS[b.shape](k));

function sign(text) {
  const c = document.createElement("canvas"); c.width = 1024; c.height = 176; const x = c.getContext("2d"); x.font = "400 150px 'Instrument Serif','Songti SC','Noto Serif SC',Georgia,serif"; x.textBaseline = "middle"; const [n, ...w] = text.split("  "); x.fillStyle = "#c92f14"; x.fillText(n, 8, 92); x.fillStyle = tone.ink; x.fillText(globalThis.KH_TR?.t(w.join(" ")) ?? w.join(" "), 26 + x.measureText(n).width, 92);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 12; return new T.Mesh(new T.PlaneGeometry(8.6, 1.48), new T.MeshBasicMaterial({ map: t, transparent: true, toneMapped: false }));
}
function windowAt(k, x, y, z, w, h, side) { // side: on the left wall
  const s = k.sub(x, y, z); if (side) s.g.rotation.y = Math.PI / 2; s.put(skyMat, new T.PlaneGeometry(w, h), 0, 0, 0.02); const f = M.black; for (const a of [-1, 1]) { s.box(f, 0.13, h + 0.2, 0.2, a * w / 2, 0, 0.05, { r: 0.02 }); s.box(f, w + 0.2, 0.13, 0.2, 0, a * h / 2, 0.05, { r: 0.02 }); } for (let i = 1; i < 3; i++) s.box(f, 0.07, h, 0.12, -w / 2 + i * w / 3, 0, 0.06, { r: 0.01 }); s.box(f, w, 0.07, 0.12, 0, h * 0.2, 0.06, { r: 0.01 }); s.box(M.oak, w + 0.5, 0.1, 0.42, 0, -h / 2 - 0.1, 0.18);
  s.cyl(M.black, 0.035, 0.035, w + 1.5, 0, h / 2 + 0.3, 0.25, { rz: Math.PI / 2, s: 12 }); for (const a of [-1, 1]) { const G = new T.PlaneGeometry(0.85, h + 0.75, 40, 1), P = G.attributes.position; for (let i = 0; i < P.count; i++) P.setZ(i, Math.sin(P.getX(i) * 34) * 0.07); G.computeVertexNormals(); s.put(tone.cloth, G, a * (w / 2 + 0.32), -0.1, 0.27); }
}
function pendant(k, x, z, y = 6.1) { k.cyl(M.black, 0.016, 0.016, 2.2, x, y + 1.35, z, { s: 6 }); k.lathe(M.black, [[0.05, 0.42], [0.12, 0.4], [0.2, 0.26], [0.52, 0.06], [0.56, 0], [0.53, 0], [0.19, 0.22]], x, y, z); k.sph(bulbMat, 0.15, x, y + 0.08, z, { s: 16 }); }
let beltTex;
function rooms() {
  if (shell) { scene.remove(shell); lamps.forEach(l => scene.remove(l)); } lamps = []; shell = new T.Group(); scene.add(shell); reseed(42);
  const wt = plaster(tone.wall), wall = std("#fff", { map: wt, roughness: 0.95 }), cap = std(tone.cap, { roughness: 0.8 }), k = kit();
  k.box(M.oak, 75.5, 0.55, 29.6, 0, -0.05, 0.3, { r: 0.05 }); k.box(std(tone.under), 75.1, 0.6, 29.2, 0, -0.55, 0.3, { r: 0.04 });
  const F = { intake: ["concrete", "#e2dccf", 3, 2.3], library: ["herring", "#e3b984", 3, 2.3], forge: ["tiles", "#dba68f", 2.4, 1.85], harness: ["planks", "#eed8b2", 2, 1.5], fleet: ["terrazzo", "#f5efe4", 2.4, 1.85], proof: ["herring", "#cfa67d", 3, 2.3], studio: ["planks", "#e4d5bd", 2, 1.5], lab: ["tiles", "#c3d3e0", 2.4, 1.85] };
  beltTex = paint(256, 128, (x, w, h) => { x.fillStyle = "#c4ccdc"; x.fillRect(0, 0, w, h); for (let i = 0; i < 900; i++) { x.fillStyle = i % 2 ? "#fff" : "#000"; x.globalAlpha = 0.05; x.fillRect(rnd(w), rnd(h), 3, 2); } x.globalAlpha = 1; x.strokeStyle = "#ee6f4c"; x.lineWidth = 15; x.lineJoin = "round"; x.lineCap = "round"; for (const o of [40, 168]) { x.beginPath(); x.moveTo(o, 30); x.lineTo(o + 36, 64); x.lineTo(o, 98); x.stroke(); } }, 6.5, 1);
  for (const r of ROOMS) {
    const back = r.z < 0, L = r.x - RW / 2, zb = r.z - RD / 2, [ft, fc, rx, ry] = F[r.id], ftx = FLOORS[ft](fc); ftx.repeat.set(rx, ry);
    const fl = mesh(new T.PlaneGeometry(RW + 0.95, RD + 1.15), std("#fff", { map: ftx, bumpMap: ftx, bumpScale: 0.5, roughness: ft === "terrazzo" ? 0.28 : ft === "concrete" ? 0.6 : 0.46 }), r.x, 0.235, r.z + 0.3, shell); fl.rotation.x = -Math.PI / 2;
    const h = back ? WALL : 1.35, wm = r.id === "forge" ? M.brick : wall; k.box(wm, RW + 1.0, h, 0.42, r.x, 0.23 + h / 2, zb, { r: 0.015 }); k.box(cap, RW + 1.04, 0.09, 0.5, r.x, 0.26 + h, zb, { r: 0.02 }); if (back) k.box(std(new T.Color(r.color).lerp(new T.Color("#8a6a48"), 0.1)), RW + 0.9, 0.05, 0.3, r.x, 0.325 + h, zb, { r: 0.01 }); k.box(back ? M.walnut : M.oak, RW + 0.4, 0.24, 0.06, r.x, 0.36, zb + 0.24, { r: 0.01 });
    if (r.x < -20) { const w = back ? WALL : 2.6; k.box(wall, 0.42, w, RD + 0.95, L - 0.25, 0.23 + w / 2, r.z + 0.3, { r: 0.015 }); k.box(cap, 0.5, 0.09, RD + 1, L - 0.25, 0.26 + w, r.z + 0.3, { r: 0.02 }); k.box(M.walnut, 0.06, 0.24, RD, L + 0.0, 0.36, r.z, { r: 0.01 }); }
    else for (const [z, d] of [[-3.65, 5.7], [4.25, 5.0]]) { k.box(wall, 0.3, 1.25, d, L - 0.45, 0.85, r.z + z, { r: 0.015 }); k.box(cap, 0.38, 0.08, d + 0.05, L - 0.45, 1.5, r.z + z, { r: 0.02 }); }
    // conveyor: frame, rails, rollers and a moving belt
    for (const s of [-1, 1]) { k.box(M.steel, RW + 0.9, 0.2, 0.08, r.x, 0.44, r.z + 0.25 + s * 0.62, { r: 0.02 }); for (let i = 0; i < 12; i++) k.cyl(M.char, 0.045, 0.045, 0.1, L + 0.6 + i * 1.5, 0.44, r.z + 0.25 + s * 0.67, { rx: Math.PI / 2, s: 10 }); }
    const bt = mesh(new T.PlaneGeometry(RW + 0.9, 1.16), std("#fff", { map: beltTex, roughness: 0.8 }), r.x, 0.5, r.z + 0.25, shell); bt.rotation.set(-Math.PI / 2, 0, r.flip ? Math.PI : 0);
    const s = sign(`${ROOMS.indexOf(r) + 1}  ${r.name}`); if (back) { s.position.set(L + 5.1, 4.95, zb + 0.27); k.box(M.oak, 0.01, 0.01, 0.01, 0, -1, 0); } else { s.position.set(L + 5.2, 0.262, r.z + RD / 2 - 0.55); s.rotation.x = -Math.PI / 2; s.scale.setScalar(0.92); } shell.add(s);
    const pl = new T.PointLight("#ffcf90", 0, 17, 1.7); pl.position.set(r.x, 5.4, r.z + 0.6); scene.add(pl); lamps.push(pl); for (const x of [-4.2, 4.2]) pendant(k, r.x + x, r.z + 0.3);
  }
  // Back row props, built around the old centre and shifted one bay left
  const K0 = k; { const k = K0.sub(-9.25, 0, 0);
  windowAt(k, -22.2, 2.75, -13.45, 3.9, 2.8); windowAt(k, -15, 2.75, -13.45, 3.9, 2.8); windowAt(k, -27.3, 2.75, -9.6, 3.9, 2.8, 1); windowAt(k, -27.3, 2.75, -3.6, 3.9, 2.8, 1);
  k.plant(-26.2, 0.23, -12.5, 1.25); k.crate(0.9, -11.2, 0.23, -12.3, 0.2); k.crate(0.75, -11.1, 1.13, -12.3, -0.15); k.crate(0.8, -12.3, 0.23, -12.5, 0.5);
  // Library: a full wall of books
  for (let c = 0; c < 6; c++) { const x = -7.3 + c * 2.92; k.box(M.walnut, 0.1, 4.0, 0.5, x - 1.46, 2.23, -13.2, { r: 0.01 }); if (c === 2) { windowAt(k, x, 2.75, -13.44, 1.9, 2.8); continue; } k.box(M.walnut, 2.9, 4.0, 0.04, x, 2.23, -13.42, { r: 0 }); for (let i = 0; i < 6; i++) { k.box(M.walnut, 2.9, 0.07, 0.5, x, 0.3 + i * 0.77, -13.2, { r: 0.01 }); if (i < 5) { let X = x - 1.38; while (X < x + 1.3) { const t = rnd(0.15, 0.06), H = rnd(0.64, 0.42); if (rnd() > 0.05) k.box([M.terra, M.navy, M.cream, M.sage, M.mustard, M.slate, M.rust, M.sand, M.forest][Math.floor(rnd(8.99))], t, H, 0.36, X + t / 2, 0.335 + i * 0.77 + H / 2, -13.17, { r: 0 }); X += t + 0.008; } } } } k.box(M.walnut, 0.1, 4.0, 0.5, 8.76, 2.23, -13.2, { r: 0.01 });
  for (const x of [-4.4, -3.75]) k.tube(M.oak, [[x, 0.25, -12.1], [x, 4.6, -12.85]], 0.045); for (let i = 1; i < 11; i++) k.cyl(M.oak, 0.03, 0.03, 0.65, -4.075, 0.25 + i * 0.4, -12.1 - i * 0.069, { rz: Math.PI / 2, s: 10 });
  // Forge: brick, duct, tools
  windowAt(k, 22.6, 2.75, -13.45, 3.9, 2.8); k.tube(M.steel, [[10.2, 3.8, -12.95], [15, 3.8, -12.95], [19.6, 3.8, -12.95]], 0.24, { t: 0 }); for (let i = 0; i < 6; i++) k.tor(M.char, 0.26, 0.03, 10.8 + i * 1.7, 3.8, -12.95, { ry: Math.PI / 2 }); k.tube(M.copper, [[10.2, 3.25, -13.05], [19.6, 3.25, -13.05]], 0.08, { t: 0 }); k.tube(M.copper, [[10.2, 3.02, -13.05], [19.6, 3.02, -13.05]], 0.05, { t: 0 }); k.box(M.oak, 5, 1.05, 0.08, 14.6, 2.2, -13.2); for (let i = 0; i < 13; i++) { const x = 12.4 + i * 0.36; k.box(i % 3 ? M.steel : M.black, 0.06, 0.62, 0.05, x, 2.1, -13.13); k.box([M.steel, M.terra, M.steel, M.mustard][i % 4], i % 2 ? 0.24 : 0.12, 0.16, 0.07, x, 2.45, -13.12); }
  k.plant(10.4, 0.23, -12.4, 0.9); }
  // Harness, on the back wall: a peg board of finished scripts
  windowAt(k, 33.4, 2.75, -13.45, 3.9, 2.8); windowAt(k, 22.2, 2.75, -13.45, 3.9, 2.8); k.box(M.birch, 4.6, 2.2, 0.08, 27.8, 2.75, -13.25); for (let i = 0; i < 15; i++) { const x = 26.0 + (i % 5) * 0.9, y = 3.45 - Math.floor(i / 5) * 0.7; k.box(M.paper, 0.6, 0.52, 0.02, x, y, -13.19, { r: 0, rz: rnd(0.05, -0.05) }); k.box([M.terra, M.sky, M.sage][i % 3], 0.6, 0.12, 0.022, x, y + 0.2, -13.185, { r: 0 }); for (let n = 0; n < 3; n++) k.box(M.char, 0.4 - n * 0.09, 0.025, 0.01, x - 0.05, y + 0.06 - n * 0.09, -13.178, { r: 0 }); }
  // Front rooms
  for (const [x, z, h] of [[-35.4, 1.9, 1.25], [-19.2, 13.2, 1], [-0.9, 13.2, 0.95], [17.4, 13.2, 0.95], [35.4, 13.2, 1.05], [-18.3, 1.85, 0.8], [0.4, 1.85, 0.85], [35.6, 1.8, 0.95], [35.6, -12.5, 1.1], [18.9, -12.4, 0.8]]) k.plant(x, 0.23, z, h);
  shell.add(k.done()); setHour(hour);
}
function socket(s) {
  const r = ROOMS.find(r => r.id === s.room), g = new T.Group(), k = kit(); g.position.copy(spot(r, s.seq)); g.position.y = 0.24; k.box(M.char, 3.72, 0.08, 3.3, 0, 0.04, 0, { r: 0.04 }); const d = k.done(); g.add(d);
  const p = new T.Mesh(new T.BoxGeometry(3.4, 0.05, 2.98), tone.pad); p.position.y = 0.09; p.receiveShadow = true; g.add(p); const q = kit(); for (const a of [-1, 1]) for (const b of [-1, 1]) { q.box(M.white, 0.55, 0.03, 0.07, a * 1.32, 0.13, b * 1.38, { r: 0.01 }); q.box(M.white, 0.07, 0.03, 0.55, a * 1.56, 0.13, b * 1.14, { r: 0.01 }); q.cyl(M.brass, 0.09, 0.09, 0.05, a * 0.9, 0.13, b * 0.8, { s: 16 }); } q.box(M.white, 0.75, 0.04, 0.13, 0, 0.14, 0, { r: 0.02 }); q.box(M.white, 0.13, 0.04, 0.75, 0, 0.14, 0, { r: 0.02 }); g.add(q.done());
  g.userData.pad = p; g.traverse(o => { if (o.isMesh) o.userData.socket = s.id; }); scene.add(g); return g;
}
function rebuild(st) {
  for (const m of meshes.values()) scene.remove(m); for (const m of pads.values()) scene.remove(m); meshes.clear(); pads.clear(); anims.length = 0; pick.length = 0;
  for (const b of st.blocks) { const g = build(b); g.position.copy(spot(ROOMS.find(r => r.id === b.room), b.seq)); g.position.y = 0.24; if (b.fresh && !still) { g.position.y = 10; g.userData.drop = 1; } g.traverse(o => { if (o.userData.anim) anims.push(o); if (o.userData.bar) g.userData.barG = o; if (o.userData.fill) g.userData.fillG = o; }); scene.add(g); meshes.set(b.id, g); pick.push(g); }
  for (const s of SOCKETS) if (!st.placed[s.id]) { const g = socket(s); pads.set(s.id, g); pick.push(g); } if (hot) heat(true); dirty = true;
}
const at = id => meshes.get(id)?.position, port = id => at(id).clone().setY(3.9);
const arc = (a, b, l) => { const p = port(a), q = port(b), d = p.distanceTo(q), m = p.clone().lerp(q, 0.5); m.y += l ? Math.min(10, 4 + d * 0.2) : Math.min(5, 1.1 + d * 0.13); return new T.QuadraticBezierCurve3(p, m, q); };
function routes(steps, loops) {
  lines.splice(0).forEach(t => { scene.remove(t); t.geometry.dispose(); }); const sg = new T.MeshPhysicalMaterial({ color: dark ? "#cfe4ff" : "#dff3ff", transparent: true, opacity: 0.1, roughness: 0.3, depthWrite: false });
  const line = (c, m) => { const n = Math.ceil(c.getLength() * 3); for (const [r, mt] of [[0.15, m], [0.24, sg]]) { const t = new T.Mesh(new T.TubeGeometry(c, n, r, 14), mt); t.castShadow = r > 0.2; scene.add(t); lines.push(t); } const k = kit(), N = Math.max(2, Math.round(c.getLength() / 2.6)); for (let i = 0; i <= N; i++) { const p = c.getPointAt(i / N), q = new T.Euler().setFromQuaternion(new T.Quaternion().setFromUnitVectors(V(0, 0, 1), c.getTangentAt(i / N))); k.tor(M.steel, 0.24, 0.045, p.x, p.y, p.z, { rx: q.x, ry: q.y, rz: q.z, s: 24 }); } const g = k.done(); g.children.forEach(o => (o.castShadow = true)); g.geometry = { dispose() {} }; scene.add(g); lines.push(g); };
  const hot = new T.MeshBasicMaterial({ toneMapped: false, color: dark ? "#ff8a3a" : "#e03a1e" }), vio = new T.MeshBasicMaterial({ toneMapped: false, color: dark ? "#4cc9ea" : "#1f3fb5" }); for (let i = 1; i < steps.length; i++) if (at(steps[i - 1]) && at(steps[i])) line(arc(steps[i - 1], steps[i]), hot); for (const l of loops) if (at(l.from) && at(l.to)) { const c = arc(l.from, l.to, 1); line(c, vio); const k = new T.Mesh(new T.ConeGeometry(0.27, 0.66, 24), vio); k.position.copy(c.getPoint(0.95)); k.quaternion.setFromUnitVectors(V(0, 1, 0), c.getTangent(0.95)); scene.add(k); lines.push(k); } dirty = true;
}
let packet, ride;
function send(a, b, loop, ms) { if (!at(a) || !at(b)) return Promise.resolve(); if (still) return Promise.resolve(); packet.visible = true; packet.children[0].material = loop ? packet.userData.v : packet.userData.o; const c = arc(a, b, loop); return new Promise(done => (ride = { c, t: 0, ms, done })); }
function hush() { if (ride) { ride.done("cut"); ride = null; } packet.visible = false; dirty = true; }
let sel, act;
function mark(s, a) { sel = s; act = a; for (const [id, g] of meshes) { g.userData.ring.visible = id === sel || id === act; g.userData.ring.material = id === act ? packet.userData.y : packet.userData.o; } dirty = true; }
const HEAT = { wired: "#2fb573", built: "#4f7fe8", new: "#b04fd0", part: "#f0a52c", none: "#e0523f" }; let hot = false; function heat(v) { hot = v; for (const g of meshes.values()) g.userData.pad.color.copy(v ? new T.Color(HEAT[g.userData.state]) : g.userData.tone); dirty = true; }
function offer(ids) { for (const [id, g] of pads) g.userData.pad.material = !ids ? tone.pad : ids.includes(id) ? M.ledG : tone.no; dirty = true; }

// ---- camera: frame any box from any angle
function frameBox(c, s, th, ph, fov, pad = 0.93) {
  const cm = new T.PerspectiveCamera(fov, el.clientWidth / Math.max(1, el.clientHeight), 1, 900), t = c.clone(); let r = 60; const pts = []; for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) pts.push(V(c.x + x * s.x / 2, c.y + y * s.y / 2, c.z + z * s.z / 2)); const H0 = Math.max(300, el.clientHeight), top = 1 - 2 * 84 / H0, lo = -1 + 2 * 60 / H0;
  for (let i = 0; i < 14; i++) { cm.position.set(t.x + r * Math.sin(ph) * Math.sin(th), t.y + r * Math.cos(ph), t.z + r * Math.sin(ph) * Math.cos(th)); cm.lookAt(t); cm.updateMatrixWorld(); let x0 = 9, x1 = -9, y0 = 9, y1 = -9; for (const p of pts) { const q = p.clone().project(cm); x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, q.y); y1 = Math.max(y1, q.y); } const e = V(0, 0, 0).setFromMatrixColumn(cm.matrixWorld, 0), u = V(0, 0, 0).setFromMatrixColumn(cm.matrixWorld, 1), H = r * Math.tan(fov * Math.PI / 360); t.addScaledVector(e, (x0 + x1) / 2 * H * cm.aspect).addScaledVector(u, ((y0 + y1) / 2 - (top + lo) / 2) * H); r *= Math.max((x1 - x0) / 2 / pad, (y1 - y0) / (top - lo) / pad * 1.02); } return { t, r, th, ph, fov };
}
let where = "all", touched = false;
function look(what) {
  where = what; touched = false; const room = ROOMS.find(x => x.id === what), b = at(what); let w; opts.where?.(what); rig.eye = what?.startsWith?.("eye:") ? what.slice(4) : null;
  if (what?.startsWith?.("eye:")) { const r = ROOMS.find(x => x.id === what.slice(4)); w = { t: V(r.x - 0.5, 2.0, r.z - 1.2), r: 10.5, th: 0.42, ph: 1.42, fov: 52 }; }
  else if (room) w = frameBox(V(room.x, 2.2, room.z), V(RW, 4.4, RD), 0.5, 0.94, 22); else if (b) w = frameBox(V(b.x, 1.9, b.z), V(4.6, 3.8, 4.2), 0.5, 1.02, 22, 0.8); else if (what === "top") w = frameBox(V(0, 1, 0.3), V(75.5, 1, 30), 0, 0.03, 20); else w = frameBox(V(0, 1.8, 0.3), V(75.5, 4.6, 29.6), 0.34, 0.8, 20, 0.985);
  rig.want = w; if (still) { Object.assign(rig, w); rig.want = null; } dirty = true;
}
let hit;
function caster() { const r = new T.Raycaster(); return (x, y) => { const b = el.getBoundingClientRect(); r.setFromCamera(new T.Vector2((x - b.left) / b.width * 2 - 1, 1 - (y - b.top) / b.height * 2), cam); const h = r.intersectObjects(pick, true).find(h => h.object.visible && (h.object.userData.block || h.object.userData.socket)); return h ? h.object.userData : null; }; }
const clampR = r => Math.min(340, Math.max(6, r));
function controls(cv) {
  const ps = new Map(); let moved = 0, gap = 0, lastHover = 0; cv.addEventListener("pointerdown", e => { cv.setPointerCapture(e.pointerId); ps.set(e.pointerId, [e.clientX, e.clientY]); moved = gap = 0; });
  cv.addEventListener("pointermove", e => {
    if (!ps.has(e.pointerId)) { if (e.timeStamp - lastHover < 50) return; lastHover = e.timeStamp; const h = hit(e.clientX, e.clientY); cv.style.cursor = h ? "pointer" : "grab"; opts.hover(h); return; } const o = ps.get(e.pointerId), dx = e.clientX - o[0], dy = e.clientY - o[1]; ps.set(e.pointerId, [e.clientX, e.clientY]); moved += Math.abs(dx) + Math.abs(dy); if (moved < 5) return;
    if (ps.size === 2) { const [a, b] = [...ps.values()], g = Math.hypot(a[0] - b[0], a[1] - b[1]); if (gap) rig.r = clampR(rig.r * gap / g); gap = g; } else if (e.shiftKey || e.buttons === 2) { const k = rig.r * Math.tan(rig.fov * Math.PI / 360) * 2 / el.clientHeight; rig.t.x -= (dx * Math.cos(rig.th) + dy * Math.sin(rig.th)) * k; rig.t.z -= (dy * Math.cos(rig.th) - dx * Math.sin(rig.th)) * k; } else { rig.th -= dx * 0.005; rig.ph = Math.min(1.46, Math.max(0.03, rig.ph - dy * 0.005)); } rig.want = null; touched = dirty = true;
  });
  const up = e => { if (ps.delete(e.pointerId) && moved < 6 && e.type === "pointerup") opts.click(hit(e.clientX, e.clientY)); }; cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up); cv.addEventListener("contextmenu", e => e.preventDefault()); cv.addEventListener("wheel", e => { e.preventDefault(); rig.want = null; rig.r = clampR(rig.r * Math.exp(e.deltaY * 0.0011)); dirty = true; }, { passive: false });
}
const zoom = k => { rig.want = { t: rig.t.clone(), r: clampR(rig.r * k), th: rig.th, ph: rig.ph, fov: rig.fov }; dirty = true; };
function setHour(h) {
  ren.toneMappingExposure = dark ? 0.84 : 0.9;
  hour = h; const a = (h - 6) / 12 * Math.PI, e = Math.sin(a), day = Math.min(1, Math.max(0, (e + 0.08) * 2.6)), low = Math.max(0, 1 - Math.abs(e) * 2.2) * day; sun.position.set(e > -0.05 ? Math.cos(a) * -34 : -18, Math.max(13, e * 44), 27); sun.color.set("#cfe0ff").lerp(new T.Color("#fff0d8"), day).lerp(new T.Color("#ffb070"), low * 0.75); sun.intensity = 0.55 + day * 2.25; hemi.intensity = 0.36 + day * 0.6; hemi.color.set("#7f97cf").lerp(new T.Color("#fff9ee"), day); scene.environmentIntensity = 0.2 + day * 0.32;
  for (const l of lamps) l.intensity = (1 - day) * 85; if (bulbMat) bulbMat.emissiveIntensity = 1 + (1 - day) * 3; if (skyMat) { skyMat.emissive.set("#16244a").lerp(new T.Color("#ffffff"), day).lerp(new T.Color("#ffbf8a"), low * 0.6); skyMat.emissiveIntensity = 0.5 + day * 0.55; } dirty = true;
}
function theme(isDark) {
  dark = isDark; made.clear(); tone = dark ? { bg: "#0a0e16", grid: "#1b2740", wall: "#dbe1ee", cap: "#ffffff", under: "#7f8cad", ink: "#17150f" } : { bg: "#e6dfd1", grid: "#d8cfbd", wall: "#fbf6ec", cap: "#ffffff", under: "#d9cfbb", ink: "#17150f" }; tone.pad = std(dark ? "#b9c3d8" : "#ddd3c0", { roughness: 0.9 }); tone.no = std("#c8483c", { roughness: 0.9 }); tone.cloth = std(dark ? "#aeb9d2" : "#f4ead8", { side: T.DoubleSide, roughness: 1 });
  scene.background = new T.Color(tone.bg); if (ground) scene.remove(ground); const gt = paint(256, 256, (x, w) => { x.fillStyle = tone.bg; x.fillRect(0, 0, w, w); x.strokeStyle = tone.grid; x.lineWidth = 3; x.strokeRect(0, 0, w, w); }, 110, 110); ground = new T.Group(); const a = new T.Mesh(new T.PlaneGeometry(440, 440), new T.MeshBasicMaterial({ map: gt, color: new T.Color(dark ? 1 : 1.3, dark ? 1 : 1.3, dark ? 1 : 1.3) })), b = new T.Mesh(new T.PlaneGeometry(440, 440), new T.ShadowMaterial({ opacity: dark ? 0.5 : 0.26 })); for (const m of [a, b]) { m.rotation.x = -Math.PI / 2; ground.add(m); } b.position.y = 0.02; b.receiveShadow = true; ground.position.y = -0.88; scene.add(ground); hour = 14; rooms();
}
let last = 0, drawn = 0, slow = 0, count = 0;
function frame(t) {
  requestAnimationFrame(frame); if (document.hidden || !el.clientWidth) { last = t; return; }  /* another view is open: draw nothing */ const dt = Math.min(80, t - last) / 1000; last = t; let live = false;
  if (rig.want) { const w = rig.want, k = 1 - Math.exp(-dt * 4.2); rig.t.lerp(w.t, k); for (const p of ["r", "th", "ph", "fov"]) rig[p] += (w[p] - rig[p]) * k; if (rig.t.distanceTo(w.t) < 0.02 && Math.abs(rig.r - w.r) < 0.03) { Object.assign(rig, w); rig.want = null; } live = true; }
  if (ride) { ride.t += dt * 1000 / ride.ms; packet.position.copy(ride.c.getPointAt(Math.min(1, ride.t))); { const g = ride.c.getTangentAt(Math.min(1, ride.t)); packet.quaternion.setFromUnitVectors(V(0, 0, 1), g); } if (ride.t >= 1) { const d = ride.done; ride = null; d(); } live = true; }
  for (const g of meshes.values()) if (g.userData.drop) { g.position.y = Math.max(0.24, g.position.y - dt * 24); if (g.position.y === 0.24) g.userData.drop = 0; live = true; }
  if (!still && (live || t - drawn > 40)) { const s = t / 1000; for (const o of anims) { const k = o.userData.anim, y = (o.userData.y ??= o.position.y), x = (o.userData.x ??= o.position.x), i = o.id % 7; if (k === "turn") o.rotation.y = s * 0.45; else if (k === "roll") o.rotation.z = s * 0.35; else if (k === "tri") o.rotation.x = Math.floor(s / 2.4) * 2.094 + Math.min(1, (s % 2.4) * 1.4) * 2.094; else if (k === "bob") o.position.y = y + (Math.sin(s * 0.7) * 0.5 + 0.5) * 0.7; else if (k === "bob2") o.position.y = y + Math.sin(s * 1.4) * 0.05; else if (k === "scan") o.position.y = y + Math.sin(s * 1.1) * 0.72; else if (k === "slide") o.position.x = x + Math.sin(s * 0.8) * 0.95; else if (k === "stamp") o.position.y = y - Math.max(0, Math.sin(s * 1.7 + i)) ** 3 * 0.3; else if (k === "sway") o.rotation.y = Math.sin(s * 0.5 + i) * 0.45; else if (k === "look") o.rotation.y = Math.sin(s * 0.7 + i) * 0.45; else if (k === "tip") o.rotation.z = Math.sin(s * 0.9) * 0.07; else if (k === "needle") o.rotation.z = 0.35 + Math.sin(s * 0.8 + i) * 0.3; else if (k === "fire") o.scale.y = 0.94 + Math.sin(s * 8) * 0.03 + Math.sin(s * 13) * 0.03; } beltTex.offset.x = -(s * 0.32) % 1; live = true; }
  if (live || dirty) { const a = performance.now(); draw(); drawn = t; if (!still && ++count > 8) { slow = slow * 0.94 + dt * 1000 * 0.06; if (slow > 62 && count > 90) { count = 9; slow = 0; if (ao.enabled) ao.enabled = false; else ren.setPixelRatio(1), comp.setPixelRatio(1); } } }
}
function draw() {
  dirty = false; const { t, r, th, ph, fov } = rig; cam.fov = fov; cam.near = fov > 40 ? 0.4 : Math.max(1, r - 55); cam.far = r + 90; cam.updateProjectionMatrix(); cam.position.set(t.x + r * Math.sin(ph) * Math.sin(th), t.y + r * Math.cos(ph), t.z + r * Math.sin(ph) * Math.cos(th)); cam.lookAt(t); cam.updateMatrixWorld(); comp.render(); opts.frame();
}
function screen(id, up = 4.3) { const p = at(id) || pads.get(id)?.position; if (!p) return null; const q = V(p.x, p.y + up, p.z).project(cam); return [(q.x + 1) / 2 * el.clientWidth, (1 - q.y) / 2 * el.clientHeight, q.z]; }
function level(f) { const g = meshes.get("governor")?.userData.fillG; if (g) { g.scale.y = Math.max(0.05, f * 1.95); dirty = true; } }
function bar(id, open) { const b = meshes.get(id)?.userData.barG; if (b) { b.rotation.z = open ? 1.2 : 0; dirty = true; } }
function thumbs(list) {
  const r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }), out = {}; r.setSize(200, 156); r.toneMapping = T.NeutralToneMapping; r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; const s = new T.Scene(); const pm = new T.PMREMGenerator(r); s.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; s.environmentIntensity = 0.45; s.add(new T.HemisphereLight("#fff9ee", "#d8b98c", 0.9)); const d = new T.DirectionalLight("#fff0d8", 2.6); d.position.set(-4, 7, 6); d.castShadow = true; d.shadow.mapSize.set(1024, 1024); Object.assign(d.shadow.camera, { left: -3, right: 3, top: 4, bottom: -3 }); d.shadow.normalBias = 0.03; s.add(d); const c = new T.PerspectiveCamera(20, 200 / 156, 1, 60); c.position.set(6.6, 6.7, 12); c.lookAt(0, 1.35, 0);
  for (const b of list) { reseed(9); const k = kit(); shapeOf(b)(k); const g = k.done(); s.add(g); r.render(s, c); out[b.key] = r.domElement.toDataURL("image/webp", 0.86); s.remove(g); g.traverse(o => o.geometry?.dispose()); } pm.dispose(); r.dispose(); r.forceContextLoss(); return out;
}
function init(host, o) {
  el = host; opts = o; still = matchMedia("(prefers-reduced-motion:reduce)").matches; ren = new T.WebGLRenderer({ antialias: false, powerPreference: "high-performance" }); const small = matchMedia("(pointer:coarse)").matches, pr = Math.min(devicePixelRatio, small ? 1.5 : 2); ren.setPixelRatio(pr); ren.shadowMap.enabled = true; ren.shadowMap.type = T.PCFSoftShadowMap; ren.toneMapping = T.NeutralToneMapping; ren.toneMappingExposure = 1.0; ren.domElement.setAttribute("aria-hidden", "true"); el.prepend(ren.domElement);
  scene = new T.Scene(); cam = new T.PerspectiveCamera(20, 1, 1, 400); const pm = new T.PMREMGenerator(ren); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; makeMaterials(); bulbMat = lit("#ffe2b0", 1.5);
  skyMat = new T.MeshStandardMaterial({ color: "#000", emissive: "#fff", emissiveMap: paint(256, 256, (x, w) => { const g = x.createLinearGradient(0, 0, 0, w); g.addColorStop(0, "#9fcbe6"); g.addColorStop(0.62, "#dff0f4"); g.addColorStop(0.64, "#a9c39a"); g.addColorStop(1, "#7fa17a"); x.fillStyle = g; x.fillRect(0, 0, w, w); x.fillStyle = "#ffffffb0"; for (const [a, b, r] of [[60, 60, 22], [84, 54, 28], [112, 64, 20], [190, 100, 18], [210, 96, 24]]) { x.beginPath(); x.ellipse(a, b, r * 1.5, r * 0.7, 0, 0, 7); x.fill(); } x.fillStyle = "#5f8560"; for (let i = 0; i < 12; i++) { x.beginPath(); x.arc(i * 25, 172 + (i % 3) * 6, 18, 0, 7); x.fill(); } }), roughness: 0.2 });
  hemi = new T.HemisphereLight("#fff9ee", "#d9b98d", 1); scene.add(hemi); sun = new T.DirectionalLight("#fff0d8", 3); sun.castShadow = true; sun.shadow.mapSize.set(Math.min(small ? 2048 : 8192, ren.capabilities.maxTextureSize), small ? 1024 : 4096); Object.assign(sun.shadow.camera, { left: -46, right: 46, top: 30, bottom: -30, near: 4, far: 130 }); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.035; sun.shadow.radius = 3; scene.add(sun);
  packet = new T.Group(); packet.userData = { o: lit("#f0502c", 0.9), v: lit("#2f56e0", 1), y: lit("#ffb700", 1) }; packet.add(new T.Mesh(new T.CapsuleGeometry(0.3, 0.72, 10, 28).rotateX(Math.PI / 2), packet.userData.o)); for (const z of [-0.34, 0, 0.34]) { const q = new T.Mesh(new T.TorusGeometry(0.33, 0.05, 10, 40), M.white); q.position.z = z; packet.add(q); } packet.visible = false; scene.add(packet);
  comp = new EffectComposer(ren, new T.WebGLRenderTarget(4, 4, { samples: 4, type: T.HalfFloatType })); comp.addPass(new RenderPass(scene, cam)); ao = new GTAOPass(scene, cam, 4, 4); ao.updateGtaoMaterial({ radius: 0.95, distanceExponent: 1.4, thickness: 2, scale: 1.25, samples: 16, distanceFallOff: 1, screenSpaceRadius: false }); ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, radiusExponent: 1.5, rings: 2, samples: 16 }); ao.overrideVisibility = function () { this.scene.traverse(o => { this._visibilityCache.set(o, o.visible); if (o.isPoints || o.isLine || o.material?.transparent || o.material?.wireframe) o.visible = false; }); }; comp.addPass(ao); ao.enabled = !small; comp.addPass(new OutputPass());
  hit = caster(); controls(ren.domElement); const size = () => { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; ren.setSize(w, h); comp.setPixelRatio(ren.getPixelRatio()); comp.setSize(w, h); cam.aspect = w / h; if (shell) { if (!touched) look(where); draw(); } }; new ResizeObserver(size).observe(el); size(); requestAnimationFrame(frame);
}
window.Foundry = { heat, home: () => where, snap: () => { draw(); return ren.domElement.toDataURL("image/jpeg", 0.85); }, init, theme, rebuild, routes, send, hush, mark, offer, look, zoom, screen, level, bar, thumbs, hour: setHour, getHour: () => hour, at: (x, y) => hit(x, y), rig, ao: v => { ao.enabled = v; dirty = true; }, aoSet: v => { ao.updateGtaoMaterial(v); dirty = true; }, near: () => rig.r * Math.tan(rig.fov * Math.PI / 360) < 13, eye: () => rig.eye, info: () => { let t = 0, m = 0; scene.traverse(o => { if (o.isMesh) { m++; const g = o.geometry; t += (g.index ? g.index.count : g.attributes?.position?.count || 0) / 3; } }); return { meshes: m, triangles: Math.round(t), ao: ao.enabled, slow }; } };
