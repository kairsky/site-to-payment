// Здания: школа из четырёх блоков и башня бизнес-центра. Объём кладки, окон и отделки берётся из модели стройки.
import * as THREE from 'three';
import { Kit, instMat, rng } from './kit.js';
import { ease } from './stage.js';

const G = 6;
const H = 3.6;
const P0 = 0.35;
const T = 0.3;
const TOP = 999;
export const BLOCKS = {
  А: { x: -27, z: 3, w: 18, d: 54, n: 3, skip: ['+x-first'] },
  Б: { x: 27, z: 3, w: 18, d: 54, n: 3 },
  В: { x: 0, z: -16, w: 36, d: 18, n: 3, skip: ['+x', '-x'] },
  спортзал: { x: -62, z: -6, w: 24, d: 36, n: 1, h: 9 },
  башня: { x: 128, z: -44, w: 30, d: 30, n: 16, tower: true },
};
const C = {
  block: '#e9e3d6',
  conc: '#b8b1a5',
  plaster: '#f6f2ea',
  form: '#efaf1c',
  steel: '#8f8a83',
  rail: '#e2572b',
  roof: '#5a5650',
  frame: '#f3f1ec',
  glass: '#8fb6cc',
  wood: '#c99b62',
};

export class School {
  constructor(stage) {
    this.stage = stage;
    this.U = stage.U;
    const s = stage.scene;
    const U = stage.U;
    const box = new THREE.BoxGeometry(1, 1, 1);
    this.r = rng(5);
    this.walls = new Kit(s, box, instMat(U, { pattern: 'block' }), 2600);
    this.conc = new Kit(s, box, instMat(U, { pattern: 'concrete' }), 1500);
    this.trim = new Kit(s, box, instMat(U, {}), 5200, { receive: true });
    this.glass = new Kit(s, box, instMat(U, { lit: true, edge: false }), 1500, { cast: false });
    this.thin = new Kit(s, new THREE.BoxGeometry(1, 1, 1), instMat(U, { edge: false }), 5200, { receive: false });
    this.lines = new Kit(s, box, instMat(U, { emissive: 1.0, edge: false }), 160, { cast: false, receive: false });
    this.ghosts = this.ghostKit(s, box);
    this.bays = {};
    this.win = {};
    this.colm = {};
    this.slab = {};
    this.roofs = {};
    this.fin = [];
    this.temp = [];
    for (const [id, b] of Object.entries(BLOCKS)) this.block(id, b);
    this.outlinePool();
    this.flags = [];
  }

  ghostKit(s, box) {
    const m = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.NormalBlending,
      uniforms: { uTime: this.U.uTime, uOn: { value: 0 }, uCol: { value: new THREE.Color('#ff2a10') } },
      vertexShader:
        'varying vec3 vP; varying vec3 vN; varying vec3 vV; void main(){ vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vP = w.xyz; vN = normal; vV = cameraPosition - w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: `varying vec3 vP, vN, vV; uniform float uTime, uOn; uniform vec3 uCol; void main(){ vec2 q = abs(vN.x) > 0.5 ? vP.zy : vP.xy; float d = fract((q.x + q.y) * 0.55 - uTime * 0.22); float w = fwidth((q.x + q.y) * 0.55); float band = smoothstep(0.46 - w, 0.46 + w, d) * (1.0 - smoothstep(0.96 - w, 0.96 + w, d));
        float row = smoothstep(0.90, 1.0, fract(vP.y / 0.25)); float sweep = smoothstep(0.0, 1.0, uOn * 1.35 - (vP.z + 24.0) / 160.0); float a = (0.20 + 0.42 * band + 0.10 * row) * sweep; gl_FragColor = vec4(uCol * (1.15 + 0.5 * band), a); }`,
    });
    const im = new THREE.InstancedMesh(box, m, 220);
    im.count = 0;
    im.frustumCulled = false;
    im.renderOrder = 20;
    s.add(im);
    return im;
  }

  /** Стороны блока: точка начала, направление, длина, наружу. */
  sides(b) {
    const { x, z, w, d } = b;
    return {
      '+z': { x: x - w / 2, z: z + d / 2, dx: 1, dz: 0, len: w, nx: 0, nz: 1 },
      '-z': { x: x - w / 2, z: z - d / 2, dx: 1, dz: 0, len: w, nx: 0, nz: -1 },
      '+x': { x: x + w / 2, z: z - d / 2, dx: 0, dz: 1, len: d, nx: 1, nz: 0 },
      '-x': { x: x - w / 2, z: z - d / 2, dx: 0, dz: 1, len: d, nx: -1, nz: 0 },
    };
  }

  block(id, b) {
    const h = b.h || H;
    b.sto = h;
    const sides = this.sides(b);
    this.conc.add({ x: b.x, z: b.z, y: 0, sx: b.w + 0.9, sy: P0, sz: b.d + 0.9, color: '#a8a196' });
    this.bays[id] = {};
    this.win[id] = {};
    this.colm[id] = {};
    this.slab[id] = {};
    for (let f = 1; f <= b.n; f += 1) {
      const y = P0 + (f - 1) * h;
      const bays = (this.bays[id][f] = []);
      const wins = (this.win[id][f] = []);
      const cols = (this.colm[id][f] = []);
      if (!b.tower) {
        for (const [name, s] of Object.entries(sides)) {
          if (b.skip?.includes(name)) continue;
          const n = Math.round(s.len / G);
          for (let i = 0; i < n; i += 1) {
            const inner =
              ((id === 'А' && name === '+x') || (id === 'Б' && name === '-x')) && i <= 2 && s.z + i * G < -7.5;
            const parts = [];
            const mid = G * (i + 0.5);
            const cx = s.x + s.dx * mid - (s.nx * T) / 2;
            const cz = s.z + s.dz * mid - (s.nz * T) / 2;
            const L = G - 0.45;
            const at = (u, y0, len, hh) =>
              parts.push(
                this.walls.add({
                  x: cx + s.dx * u,
                  z: cz + s.dz * u,
                  y: y + y0,
                  sx: s.dx ? len : T,
                  sz: s.dx ? T : len,
                  sy: hh,
                  color: C.block,
                  vary: 0.05,
                  top: 0,
                }),
              );
            const clear = h - 0.24;
            if (inner) at(0, 0, L, clear);
            else if (b.h) {
              at(0, 0, L, 4.6);
              at(0, 7.4, L, clear - 7.4);
              at(-(L / 2 - 0.35), 4.6, 0.7, 2.8);
              at(L / 2 - 0.35, 4.6, 0.7, 2.8);
            } else {
              const door = f === 1 && name === '+z' && i === 1;
              at(0, 0, door ? 0.01 : L, door ? 0.01 : 0.95);
              at(-(L / 2 - 0.72), door ? 0 : 0.95, 1.44, door ? 2.85 : 1.9);
              at(L / 2 - 0.72, door ? 0 : 0.95, 1.44, door ? 2.85 : 1.9);
              at(0, 2.85, L, clear - 2.85);
            }
            bays.push({ parts, y, h: clear, cx, cz, top: 0, name, i });
            if (!inner) {
              const w = b.h ? L - 1.4 : L - 2.88;
              const wy = b.h ? y + 4.6 : y + 0.95;
              const wh = b.h ? 2.8 : 1.9;
              const g = this.glass.add({
                x: cx + s.nx * 0.03,
                z: cz + s.nz * 0.03,
                y: wy,
                sx: s.dx ? w : 0.07,
                sz: s.dx ? 0.07 : w,
                sy: wh,
                color: C.glass,
                on: 0,
                pat: 0,
              });
              const fr = [];
              for (const [u, v, a, c] of [
                [0, 0, w, 0.08],
                [0, wh - 0.08, w, 0.08],
                [-w / 2 + 0.04, 0, 0.08, wh],
                [w / 2 - 0.04, 0, 0.08, wh],
                [0, 0, 0.07, wh],
              ])
                fr.push(
                  this.trim.add({
                    x: cx + s.dx * u + s.nx * 0.07,
                    z: cz + s.dz * u + s.nz * 0.07,
                    y: wy + v,
                    sx: s.dx ? a : 0.12,
                    sz: s.dx ? 0.12 : a,
                    sy: c,
                    color: C.frame,
                    on: 0,
                  }),
                );
              wins.push({ g, fr });
            }
          }
        }
        if (!b.h)
          for (const o of [-1.5, 1.5]) {
            const alongZ = b.d > b.w;
            const n = Math.round((alongZ ? b.d : b.w) / G);
            for (let i = 0; i < n; i += 1) {
              const u = -(alongZ ? b.d : b.w) / 2 + G * (i + 0.5);
              const p = this.walls.add({
                x: b.x + (alongZ ? o : u),
                z: b.z + (alongZ ? u : o),
                y,
                sx: alongZ ? 0.2 : G - 1.5,
                sz: alongZ ? G - 1.5 : 0.2,
                sy: h - 0.24,
                color: '#dfd8ca',
                vary: 0.06,
                top: 0,
              });
              bays.push({
                parts: [p],
                y,
                h: h - 0.24,
                cx: b.x + (alongZ ? o : u),
                cz: b.z + (alongZ ? u : o),
                top: 0,
                inner: true,
              });
            }
          }
      }
      const nx = Math.round(b.w / G);
      const nz = Math.round(b.d / G);
      for (let i = 0; i <= nx; i += 1)
        for (let k = 0; k <= nz; k += 1) {
          if (b.h && i > 0 && i < nx && k > 0 && k < nz) continue;
          const edge = 0.24;
          const X = b.x - b.w / 2 + i * G;
          const Z = b.z - b.d / 2 + k * G;
          const x = X + (i === 0 ? edge : i === nx ? -edge : 0);
          const z = Z + (k === 0 ? edge : k === nz ? -edge : 0);
          cols.push(
            this.conc.add({
              x,
              z,
              y,
              sx: 0.46,
              sz: 0.46,
              sy: h - (b.h ? 0 : 0.22),
              color: C.conc,
              vary: 0.05,
              top: 0,
              glow: 0,
            }),
          );
        }
      this.slab[id][f] = b.h
        ? null
        : this.conc.add({
            x: b.x,
            z: b.z,
            y: y + h - 0.24,
            sx: b.w + 0.12,
            sy: 0.24,
            sz: b.d + 0.12,
            color: '#bdb6aa',
            on: 0,
          });
    }
    if (b.tower) this.tower(id, b);
    this.roofs[id] = this.roof(id, b);
  }

  roof(id, b) {
    const y = P0 + b.n * b.sto;
    const out = [];
    const t = (o) => out.push([this.trim, this.trim.add({ on: 0, color: C.roof, ...o })]);
    if (b.h)
      for (let i = 0; i <= b.d / G; i += 1)
        out.push([
          this.trim,
          this.trim.add({
            on: 1,
            x: b.x,
            z: b.z - b.d / 2 + i * G,
            y: y - 0.1,
            sx: b.w,
            sy: 0.7,
            sz: 0.28,
            color: '#c8502c',
            top: 0,
          }),
          'truss',
        ]);
    t({ x: b.x, z: b.z, y: y + (b.h ? 0.6 : 0), sx: b.w + 0.3, sy: 0.22, sz: b.d + 0.3, color: '#4d4a46' });
    for (const s of [-1, 1]) {
      t({
        x: b.x,
        z: b.z + s * (b.d / 2),
        y: y + (b.h ? 0.6 : 0),
        sx: b.w + 0.7,
        sy: 0.75,
        sz: 0.34,
        color: C.plaster,
      });
      t({
        x: b.x + s * (b.w / 2),
        z: b.z,
        y: y + (b.h ? 0.6 : 0),
        sx: 0.34,
        sy: 0.75,
        sz: b.d + 0.7,
        color: C.plaster,
      });
    }
    if (!b.tower)
      for (let i = 0; i < (b.d > b.w ? b.d : b.w) / 12; i += 1) {
        const u = -(b.d > b.w ? b.d : b.w) / 2 + 6 + i * 12;
        t({
          x: b.x + (b.d > b.w ? 2.4 : u),
          z: b.z + (b.d > b.w ? u : 2.4),
          y: y + 0.2 + (b.h ? 0.6 : 0),
          sx: 2.4,
          sy: 1.1,
          sz: 2.0,
          color: '#d8d4cc',
        });
      }
    return out;
  }

  tower(id, b) {
    this.curtain = {};
    for (let f = 1; f <= b.n; f += 1) {
      const y = P0 + (f - 1) * H;
      const l = (this.curtain[f] = []);
      for (const s of Object.values(this.sides(b)))
        for (let i = 0; i < 10; i += 1) {
          const u = 3 * (i + 0.5);
          l.push(
            this.glass.add({
              x: s.x + s.dx * u + s.nx * 0.18,
              z: s.z + s.dz * u + s.nz * 0.18,
              y: y + 0.12,
              sx: s.dx ? 2.9 : 0.1,
              sz: s.dx ? 0.1 : 2.9,
              sy: H - 0.28,
              color: '#7fa9c4',
              on: 0,
              pat: 0,
            }),
          );
        }
      const core = this.conc.add({ x: b.x, z: b.z, y, sx: 9, sy: H, sz: 9, color: '#a9a297', on: f <= 12 ? 1 : 0 });
      this.fin.push(() => this.conc.items[core].on || this.show(this.conc, core));
      const inner = this.walls.add({
        x: b.x,
        z: b.z,
        y,
        sx: b.w - 2.4,
        sy: H - 0.24,
        sz: b.d - 2.4,
        color: C.block,
        top: 0,
      });
      this.bays[id][f] = [{ parts: [inner], y, h: H - 0.24, cx: b.x, cz: b.z, top: 0 }];
    }
  }

  show(kit, i, on = 1) {
    kit.items[i].on = on;
    kit.put(i);
  }

  // ---------- модель стройки → сцена ----------
  /** Ставит всё по объёмам: done и plan из модели, instant без анимации. */
  set(site, { instant = true } = {}) {
    for (const [id, b] of Object.entries(BLOCKS))
      for (let f = 1; f <= b.n; f += 1) {
        const part = (k) => {
          const p = site.plan(id, f, k);
          return p ? Math.min(1, site.done(id, f, k) / p) : 0;
        };
        this.wallsTo(id, f, part('masonry'), { instant });
        const cols = this.colm[id][f];
        const nc = Math.round(cols.length * part('columns'));
        cols.forEach((c, i) => this.conc.top(c, i < nc ? TOP : 0));
        if (this.slab[id][f] !== null) this.show(this.conc, this.slab[id][f], part('slab') > 0.3 ? 1 : 0);
        this.windowsTo(id, f, part('windows'), { instant });
        if (b.tower) this.curtain[f].forEach((g, i) => this.show(this.glass, g, i < 40 * part('facade') ? 1 : 0));
        if (part('plaster')) this.plaster(id, f, part('plaster'));
      }
    for (const id of ['А', 'Б', 'В']) if (site.done(id, null, 'roof')) this.roofOn(id);
    for (const x of this.roofs['спортзал']) if (x[2]) x[0].top(x[1], TOP);
    this.dress(site);
  }
  /** Поднимает кладку этажа до доли part: пролёт за пролётом, ряд за рядом. */
  wallsTo(id, f, part, { instant = false, glow = false, dur = 2.6 } = {}) {
    const bays = this.bays[id][f];
    const outer = bays.filter((x) => !x.inner);
    const inner = bays.filter((x) => x.inner);
    const order = [...outer, ...inner];
    const full = part * order.length;
    const list = [];
    order.forEach((x, i) => {
      const want = Math.max(0, Math.min(1, full - i));
      if (Math.abs(want - x.top) > 0.001) list.push([x, want]);
    });
    list.forEach(([x, want], k) => {
      const from = x.top;
      x.top = want;
      const put = (v) => {
        const y = v >= 0.999 ? TOP : v <= 0.001 ? 0 : x.y + x.h * v;
        for (const p of x.parts) this.walls.top(p, y);
      };
      if (instant || !this.stage) {
        put(want);
        return;
      }
      if (glow)
        for (const p of x.parts) {
          this.walls.tint(p, '#ffc94d', 0.85);
          this.walls.glow(p, 0.55, 0);
        }
      this.stage.tween(
        Math.min(0.95, dur * 0.5),
        (e) => put(from + (want - from) * e),
        ease.inOut,
        (k / Math.max(1, list.length)) * dur * 0.6,
        () => {
          if (glow)
            this.stage.tween(
              3.5,
              (e) => {
                for (const p of x.parts) this.walls.glow(p, 0.55 - 0.41 * e, 0);
              },
              ease.out,
              0.6,
            );
        },
      );
    });
    return list.length;
  }
  windowsTo(id, f, part, { instant = false, gap = 0.05 } = {}) {
    const w = this.win[id][f];
    const n = Math.round(w.length * part);
    w.forEach((x, i) => {
      const on = i < n ? 1 : 0;
      if (this.glass.items[x.g].on === on) return;
      const set = (e) => {
        this.show(this.glass, x.g, e);
        for (const q of x.fr) this.show(this.trim, q, e);
      };
      if (instant || !on) set(on);
      else this.stage.tween(0.35, set, ease.land, i * gap);
      this.glass.pat(x.g, on && this.r() < 0.62 ? 1 : 0.03);
    });
  }
  plaster(id, f, part, color = C.plaster) {
    const outer = this.bays[id][f].filter((x) => !x.inner);
    outer.forEach((x, i) => {
      if (i >= outer.length * part) return;
      for (const p of x.parts) {
        this.walls.pat(p, 0);
        this.walls.tint(p, color);
        this.walls.glow(p, 0);
      }
    });
  }
  /** Колонны этажа до доли part и готовое перекрытие. */
  columnsTo(id, f, part, { dur = 1.6 } = {}) {
    const c = this.colm[id][f];
    const n = Math.round(c.length * part);
    const b = BLOCKS[id];
    const y = P0 + (f - 1) * b.sto;
    c.forEach((i, k) => {
      const want = k < n;
      if (this.conc.items[i].top > 0 === want) return;
      if (!want) {
        this.conc.top(i, 0);
        return;
      }
      this.conc.glow(i, 0.5, 0);
      this.stage.tween(
        dur * 0.5,
        (e) => this.conc.top(i, e >= 1 ? TOP : y + b.sto * e),
        ease.inOut,
        (k / c.length) * dur,
        () => this.stage.tween(3, (e) => this.conc.glow(i, 0.5 * (1 - e)), ease.out, 0.6),
      );
    });
  }
  slabOn(id, f) {
    const i = this.slab[id][f];
    if (i === null || this.conc.items[i].on === 1) return;
    this.conc.glow(i, 0.5, 0);
    this.stage.tween(
      0.9,
      (e) => this.show(this.conc, i, Math.max(0.001, e)),
      ease.out,
      0,
      () => this.stage.tween(3, (e) => this.conc.glow(i, 0.5 * (1 - e)), ease.out, 0.6),
    );
  }
  roofOn(id, { instant = true, delay = 0 } = {}) {
    this.roofs[id].forEach(([k, i, t], n) => {
      if (t) {
        k.top(i, TOP);
        return;
      }
      if (instant) this.show(k, i, 1);
      else this.stage.tween(0.6, (e) => this.show(k, i, e), ease.land, delay + n * 0.05);
    });
  }

  /** Приметы стройки: ограждения по краю, леса, поддоны, арматура, опалубка. */
  dress(site) {
    const rail = (id, f) => {
      const b = BLOCKS[id];
      const y = P0 + f * b.sto;
      for (const s of Object.values(this.sides(b))) {
        const n = Math.round(s.len / 3);
        for (let i = 0; i <= n; i += 1)
          this.tmp(this.thin, {
            x: s.x + s.dx * i * 3 - s.nx * 0.12,
            z: s.z + s.dz * i * 3 - s.nz * 0.12,
            y,
            sx: 0.07,
            sz: 0.07,
            sy: 1.15,
            color: C.rail,
          });
        for (const h of [0.55, 1.08])
          this.tmp(this.thin, {
            x: s.x + (s.dx * s.len) / 2 - s.nx * 0.12,
            z: s.z + (s.dz * s.len) / 2 - s.nz * 0.12,
            y: y + h,
            sx: s.dx ? s.len : 0.05,
            sz: s.dx ? 0.05 : s.len,
            sy: 0.07,
            color: C.rail,
          });
      }
    };
    rail('Б', 3);
    rail('Б', 2);
    rail('В', 2);
    rail('башня', 10);
    const bars = (id, f, every = 1) => {
      const b = BLOCKS[id];
      const y = P0 + f * b.sto;
      for (let i = 0; i <= b.w / G; i += 1)
        for (let k = 0; k <= b.d / G; k += 1) {
          if ((i + k) % every) continue;
          for (const [u, v] of [
            [-0.14, -0.14],
            [0.14, -0.14],
            [-0.14, 0.14],
            [0.14, 0.14],
          ])
            this.tmp(this.thin, {
              x: b.x - b.w / 2 + i * G + u + (i ? -0.24 : 0.24),
              z: b.z - b.d / 2 + k * G + v + (k ? -0.24 : 0.24),
              y,
              sx: 0.045,
              sz: 0.045,
              sy: 1.5 + this.r() * 0.25,
              color: '#7a4a35',
            });
        }
    };
    bars('В', 2);
    bars('башня', 11);
    const V = BLOCKS['В'];
    [
      [0, 0],
      [1, 0],
      [2, 0],
      [0, 1],
      [1, 1],
      [4, 2],
      [5, 2],
    ].forEach(([i, k]) =>
      this.tmp(this.trim, {
        x: V.x - V.w / 2 + 0.6 + i * G,
        z: V.z - V.d / 2 + 0.6 + k * G,
        y: P0 + 2 * H,
        sx: 0.85,
        sz: 0.85,
        sy: 3.1,
        color: C.form,
      }),
    );
    const pal = (x, y, z, n = 1) => {
      for (let i = 0; i < n; i += 1) {
        this.tmp(this.thin, { x: x + i * 1.5, z, y, sx: 1.2, sz: 1.0, sy: 0.14, color: C.wood });
        this.tmp(this.walls, {
          x: x + i * 1.5,
          z,
          y: y + 0.14,
          sx: 1.2,
          sz: 1.0,
          sy: 1.25,
          color: '#f2ede2',
          vary: 0.05,
          top: TOP,
        });
      }
    };
    const y2 = P0 + H;
    const y3 = P0 + 2 * H;
    pal(22, y2, 20, 3);
    pal(30, y2, 8, 2);
    pal(24, y2, -8, 2);
    pal(31, y3, 22, 3);
    pal(21, y3, 2, 2);
    pal(-12, y2, -13, 3);
    pal(-62, P0, 2, 3);
    pal(-66, P0, 5, 2);
    // леса у блока Б и вышка у блока А
    const scaf = (x, z, dx, dz, n, m, nx, nz) => {
      for (let i = 0; i <= n; i += 1)
        for (const o of [0.35, 1.55])
          this.tmp(this.thin, {
            x: x + dx * i * 2.4 + nx * o,
            z: z + dz * i * 2.4 + nz * o,
            y: 0,
            sx: 0.07,
            sz: 0.07,
            sy: m * 2 + 1.1,
            color: '#a8a7a2',
          });
      for (let l = 1; l <= m; l += 1) {
        this.tmp(this.trim, {
          x: x + dx * n * 1.2 + nx * 0.95,
          z: z + dz * n * 1.2 + nz * 0.95,
          y: l * 2,
          sx: dx ? n * 2.4 : 1.15,
          sz: dx ? 1.15 : n * 2.4,
          sy: 0.07,
          color: '#d2a769',
        });
        for (const q of [0.5, 1.02])
          this.tmp(this.thin, {
            x: x + dx * n * 1.2 + nx * 1.55,
            z: z + dz * n * 1.2 + nz * 1.55,
            y: l * 2 + q,
            sx: dx ? n * 2.4 : 0.05,
            sz: dx ? 0.05 : n * 2.4,
            sy: 0.05,
            color: '#e0a21c',
          });
      }
    };
    scaf(18, 30, 1, 0, 7, 3, 0, 1);
    scaf(36, 6, 0, 1, 10, 3, 1, 0);
    scaf(-36, -10, 0, 1, 8, 5, -1, 0);
    void site;
  }
  tmp(kit, o) {
    this.temp.push([kit, kit.add(o)]);
  }

  // ---------- подсветка места ----------
  outlinePool() {
    this.edges = [];
    for (let i = 0; i < 24; i += 1) this.edges.push(this.lines.add({ on: 0, mid: true, color: '#ffb000' }));
    this.plate = new THREE.Mesh(
      new THREE.BoxGeometry(1, 1, 1),
      new THREE.MeshBasicMaterial({ color: '#ffb000', transparent: true, opacity: 0, depthWrite: false }),
    );
    this.plate.renderOrder = 15;
    this.plate.visible = false;
    this.stage.scene.add(this.plate);
  }
  /** Рамка вокруг блока или этажей. */
  frame(id, floors = null, color = '#ffab00') {
    const key = id ? `${id}:${floors || ''}:${color}` : '';
    if (key === this.frameKey) return;
    this.frameKey = key;
    if (this.frameTween) this.frameTween.cancel();
    if (!id) {
      this.edges.forEach((e) => this.show(this.lines, e, 0));
      this.plate.visible = false;
      return;
    }
    const b = BLOCKS[id];
    const f0 = floors?.length ? Math.min(...floors) : 1;
    const f1 = floors?.length ? Math.max(...floors) : b.n;
    const y0 = P0 + (f0 - 1) * b.sto - 0.05;
    const y1 = P0 + f1 * b.sto + 0.1;
    const e = 0.75;
    const X = [b.x - b.w / 2 - e, b.x + b.w / 2 + e];
    const Z = [b.z - b.d / 2 - e, b.z + b.d / 2 + e];
    const t = 0.2;
    let n = 0;
    const seg = (x, y, z, sx, sy, sz) => {
      const i = this.edges[n];
      n += 1;
      Object.assign(this.lines.items[i], { x, y, z, sx, sy, sz, on: 1 });
      this.lines.tint(i, color);
    };
    const L = [X[1] - X[0], y1 - y0, Z[1] - Z[0]];
    for (const y of [y0, y1]) {
      for (const z of Z) seg(b.x, y, z, L[0] + t, t, t);
      for (const x of X) seg(x, y, b.z, t, t, L[2] + t);
    }
    for (const x of X) for (const z of Z) seg(x, (y0 + y1) / 2, z, t, L[1], t);
    for (let i = n; i < this.edges.length; i += 1) this.lines.items[this.edges[i]].on = 0;
    const p = this.plate;
    p.visible = true;
    p.material.color.set(color);
    p.position.set(b.x, y0 + 0.12, b.z);
    p.scale.set(L[0], 0.12, L[2]);
    this.frameTween = this.stage.tween(
      0.6,
      (k) => {
        for (let i = 0; i < n; i += 1) {
          this.lines.items[this.edges[i]].on = k;
          this.lines.put(this.edges[i]);
        }
        for (let i = n; i < this.edges.length; i += 1) this.lines.put(this.edges[i]);
        p.material.opacity = 0.22 * k;
      },
      ease.out,
    );
  }
  /** Красный «этаж из акта»: в бумаге есть, на площадке нет. */
  ghost(id, floors, on = true) {
    const u = this.ghosts.material.uniforms.uOn;
    if (this.ghostTween) this.ghostTween.cancel();
    if (!on) {
      const a = u.value;
      this.ghostKey = '';
      if (a > 0)
        this.ghostTween = this.stage.tween(
          0.5,
          (e) => {
            u.value = a * (1 - e);
          },
          ease.out,
          0,
          () => {
            this.ghosts.count = 0;
          },
        );
      return;
    }
    const key = `${id}:${floors.join()}`;
    if (this.ghostKey === key && this.ghosts.count) return;
    this.ghostKey = key;
    const m = new THREE.Matrix4();
    let n = 0;
    for (const f of floors)
      for (const x of this.bays[id][f]) {
        if (x.top > 0.99) continue;
        for (const p of x.parts) {
          const o = this.walls.items[p];
          if (n < 220) {
            m.compose(
              new THREE.Vector3(o.x, o.y + o.sy / 2, o.z),
              new THREE.Quaternion(),
              new THREE.Vector3(o.sx * 1.01, o.sy, o.sz * 1.01),
            );
            this.ghosts.setMatrixAt(n, m);
            n += 1;
          }
        }
      }
    this.ghosts.count = n;
    this.ghosts.instanceMatrix.needsUpdate = true;
    u.value = 0;
    this.ghostTween = this.stage.tween(
      1.7,
      (e) => {
        u.value = e * 1.1;
      },
      ease.inOut,
    );
  }

  /** Точка блока в пространстве: для подписей и бумаг. */
  at(id, floors = null, side = 0) {
    const b = BLOCKS[id];
    const f = floors?.length ? floors.reduce((a, x) => a + x, 0) / floors.length : (b.n + 1) / 2;
    return [b.x + (side * b.w) / 2, P0 + (f - 0.5) * b.sto, b.z];
  }
  topOf(id, extra = 2) {
    const b = BLOCKS[id];
    return [b.x, P0 + b.n * b.sto + extra, b.z];
  }

  // ---------- достроить школу ----------
  finish({ instant = false } = {}) {
    if (this.finished) return;
    this.finished = true;
    const st = this.stage;
    const later = (d, fn) => (instant ? fn() : st.tween(0.01, () => {}, ease.lin, d, fn));
    this.frame(null);
    this.ghost(null, [], false);
    for (const x of this.temp) {
      if (x[2]) continue;
      x[2] = true;
      const [k, i] = x;
      if (instant) this.show(k, i, 0);
      else st.tween(0.5, (e) => this.show(k, i, 1 - e), ease.inOut, this.r() * 1.2);
    }
    ['Б', 'В', 'спортзал', 'А', 'башня'].forEach((id, k) => this.complete(id, { delay: 0.4 + k * 0.35, instant }));
  }
  /** Достраивает одно здание: каркас, стены, отделка, окна, кровля. */
  complete(id, { delay = 0, instant = false } = {}) {
    const st = this.stage;
    const later = (d, fn) => (instant ? fn() : st.tween(0.01, () => {}, ease.lin, delay + d, fn));
    const b = BLOCKS[id];
    for (const x of this.temp) {
      const [kit, i] = x;
      const o = kit.items[i];
      if (x[2] || Math.abs(o.x - b.x) > b.w / 2 + 6 || Math.abs(o.z - b.z) > b.d / 2 + 6) continue;
      x[2] = true;
      if (instant) this.show(kit, i, 0);
      else st.tween(0.5, (e) => this.show(kit, i, 1 - e), ease.inOut, delay + this.r() * 1.2);
    }
    if (b.tower) {
      for (let f = 1; f <= b.n; f += 1)
        later(f * 0.13, () => {
          this.colm[id][f].forEach((c) => this.conc.top(c, TOP));
          this.show(this.conc, this.slab[id][f], 1);
          this.curtain[f].forEach((g) => {
            if (instant) this.show(this.glass, g, 1);
            else if (this.glass.items[g].on !== 1)
              st.tween(0.4, (e) => this.show(this.glass, g, e), ease.out, this.r() * 0.6);
            this.glass.pat(g, this.r() < 0.5 ? 1 : 0.03);
          });
        });
      for (const fn of this.fin) later(0.9, fn);
      later(2.3, () => this.roofOn(id, { instant }));
      return;
    }
    for (let f = 1; f <= b.n; f += 1) {
      const d = (f - 1) * 0.7;
      later(d, () => {
        this.colm[id][f].forEach((c) => this.conc.top(c, TOP));
        if (this.slab[id][f] !== null) this.show(this.conc, this.slab[id][f], 1);
        this.wallsTo(id, f, 1, { instant, dur: 1.4 });
      });
      later(d + 1.5, () => {
        this.plaster(id, f, 1, this.tone(id, f));
        this.windowsTo(id, f, 1, { instant, gap: 0.03 });
      });
    }
    later(1.2 + b.n * 0.6, () => this.roofOn(id, { instant }));
  }
  tone(id, f) {
    return id === 'спортзал'
      ? '#dba052'
      : id === 'В'
        ? f === 1
          ? '#d9cdb8'
          : '#f7f3ea'
        : f === 1
          ? '#d9cdb8'
          : f === 2
            ? '#f7f3ea'
            : '#f0b84e';
  }
}
export { C, G, H, P0 };
