// Площадка и город вокруг: земля, дороги, забор, кран, техника, люди, деревья, силуэт Астаны.
import * as THREE from 'three';
import { Kit, NOISE, Shape, instMat, rng, solidMat } from './kit.js';
import { ease } from './stage.js';
import { BLOCKS, H, P0 } from './school.js';

const Y = '#f5a800';
/** Крона из нескольких неровных шаров: дерево не похоже на леденец. */
function crownGeo() {
  const S = new Shape();
  const r = rng(3);
  for (const [x, y, z, k] of [
    [0, 0.08, 0, 0.36],
    [0.2, -0.12, 0.08, 0.27],
    [-0.18, -0.1, 0.12, 0.28],
    [0.02, -0.14, -0.2, 0.27],
    [-0.05, 0.27, 0.02, 0.24],
    [0.13, 0.17, -0.1, 0.24],
  ]) {
    const g = new THREE.IcosahedronGeometry(k, 2);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i += 1) {
      const v = new THREE.Vector3().fromBufferAttribute(p, i);
      const n = 1 + 0.1 * Math.sin(v.x * 31 + k * 90) * Math.sin(v.y * 27 + 2) * Math.sin(v.z * 29);
      p.setXYZ(i, v.x * n, v.y * n, v.z * n);
      const q = v.normalize();
      g.attributes.normal.setXYZ(i, q.x, q.y, q.z);
    }
    S.geo(g, new THREE.Matrix4().makeTranslation(x, y, z), '#fff');
    void r;
  }
  return S.build();
}

export class Site {
  constructor(stage, school) {
    this.stage = stage;
    this.school = school;
    this.s = stage.scene;
    this.U = stage.U;
    this.r = rng(21);
    this.gone = [];
    this.ground();
    this.city();
    this.yard();
    this.crane = this.makeCrane(7, 13, 41, 47, 0.9);
    this.crane2 = this.makeCrane(150, -26, 74, 44, 2.4);
    this.machines();
    this.people();
    this.lamps();
    this.playground();
  }

  ground() {
    const m = new THREE.MeshLambertMaterial({ color: '#ffffff' });
    m.fog = true;
    m.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, this.U);
      sh.vertexShader = `varying vec3 vWp;\n${sh.vertexShader}`.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\n vWp = (modelMatrix * vec4(transformed, 1.0)).xyz;',
      );
      sh.fragmentShader = `varying vec3 vWp; uniform float uDone, uTime; ${NOISE}
        float rect(vec2 p, vec2 a, vec2 b){ vec2 d = max(a - p, p - b); return max(d.x, d.y); }
        ${sh.fragmentShader}`.replace(
        '#include <color_fragment>',
        `#include <color_fragment>
          vec2 p = vWp.xz; float n = fbm(p * 0.09), n2 = fbm(p * 0.7); float far = smoothstep(40.0, 260.0, length(p));
          vec3 grass = mix(vec3(0.32, 0.36, 0.14), vec3(0.50, 0.44, 0.17), n) * (0.82 + 0.32 * n2); vec3 soil = mix(vec3(0.46, 0.34, 0.225), vec3(0.62, 0.49, 0.345), n) * (0.84 + 0.26 * n2);
          float tr = 0.0; { float c = p.x - 14.0 - 5.0 * sin(p.y * 0.05); float w = abs(abs(c) - 1.1); tr = smoothstep(0.42, 0.10, w) * smoothstep(64.0, 40.0, abs(p.y - 22.0)); float c2 = p.y - 40.0 - 3.0 * sin(p.x * 0.06); float w2 = abs(abs(c2) - 1.1); tr = max(tr, smoothstep(0.42, 0.10, w2) * smoothstep(75.0, 55.0, abs(p.x + 6.0))); } soil *= 1.0 - 0.24 * tr; soil = mix(soil, vec3(0.44, 0.37, 0.30), 0.55 * smoothstep(0.52, 0.72, fbm(p * 0.045 + 3.0)));
          float site = rect(p, vec2(-84.0, -36.0), vec2(56.0, 62.0)); float in1 = 1.0 - smoothstep(-0.6, 0.6, site + 2.0 * (n2 - 0.5)); float s2 = rect(p, vec2(98.0, -78.0), vec2(170.0, -6.0)); float in2 = 1.0 - smoothstep(-0.6, 0.6, s2 + 2.0 * (n2 - 0.5));
          vec3 pave = vec3(0.60, 0.58, 0.545) * (0.93 + 0.10 * n2); { vec2 g = abs(fract(p / 1.5) - 0.5) / fwidth(p / 1.5); pave *= 1.0 - 0.16 * (1.0 - min(min(g.x, g.y), 1.0)); } vec3 lawn = mix(vec3(0.20, 0.34, 0.10), vec3(0.32, 0.45, 0.13), n) * (0.86 + 0.24 * n2); float court = rect(p, vec2(-18.5, -6.5), vec2(18.5, 66.0)); float walk = min(court, min(rect(p, vec2(-84.0, 62.0), vec2(70.0, 72.0)), rect(p, vec2(-78.0, 31.0), vec2(40.0, 35.0)))); vec3 fin = mix(pave, lawn, smoothstep(-0.05, 0.05, walk)); fin = mix(fin, lawn, (1.0 - smoothstep(-0.05, 0.05, abs(abs(p.x) - 11.0) - 3.2)) * step(p.y, 58.0) * step(4.0, p.y) * step(court, 0.0));
          vec3 base = mix(grass, soil, max(in1, in2)); float wave = smoothstep(0.0, 1.0, uDone * 1.5 - length(p - vec2(-5.0, 10.0)) / 190.0); base = mix(base, fin, wave * max(in1, in2 * 0.9));
          float road = min(min(rect(p, vec2(-900.0, 74.0), vec2(900.0, 87.0)), rect(p, vec2(72.0, -900.0), vec2(84.0, 900.0))), min(rect(p, vec2(-112.0, -900.0), vec2(-101.0, 900.0)), rect(p, vec2(-900.0, -101.0), vec2(900.0, -90.0)))); float kerb = 1.0 - smoothstep(0.0, 0.25, abs(road) - 0.22); vec3 asph = vec3(0.205, 0.205, 0.215) * (0.86 + 0.28 * n2); float w = fwidth(p.x) + 0.02;
          float mark = max(max((1.0 - smoothstep(0.07, 0.07 + w, abs(p.y - 80.5))) * step(0.45, fract(p.x / 7.0)) * step(rect(p, vec2(-900.0, 74.0), vec2(900.0, 87.0)), 0.0), (1.0 - smoothstep(0.07, 0.07 + w, abs(p.x - 78.0))) * step(0.45, fract(p.y / 7.0)) * step(rect(p, vec2(72.0, -900.0), vec2(84.0, 900.0)), 0.0)), 0.0);
          asph = mix(asph, vec3(0.82), mark * 0.8); base = mix(base, asph, 1.0 - smoothstep(-0.1, 0.1, road)); float side = 1.0 - smoothstep(-0.1, 0.1, road - 3.2); base = mix(base, vec3(0.56, 0.54, 0.51) * (0.92 + 0.12 * n2), side * step(0.1, road)); base = mix(base, vec3(0.68, 0.66, 0.63), kerb * 0.9); diffuseColor.rgb = mix(base, base * 0.9, far);`,
      );
    };
    m.customProgramCacheKey = () => 'ground';
    const g = new THREE.Mesh(new THREE.PlaneGeometry(2400, 2400, 1, 1), m);
    g.rotation.x = -Math.PI / 2;
    g.receiveShadow = true;
    this.s.add(g);
  }

  city() {
    const box = new THREE.BoxGeometry(1, 1, 1);
    const b = (this.houses = new Kit(this.s, box, instMat(this.U, { pattern: 'windows', edge: false }), 260, {
      receive: true,
    }));
    const r = this.r;
    const tones = ['#d8cdb9', '#c9b79c', '#e2dccf', '#b8a78f', '#cfc3b2', '#a9b3b8', '#d9c3a0'];
    const inSite = (x, z, m) => x > -100 - m && x < 176 + m && z > -88 - m && z < 88 + m;
    for (let i = 0; i < 900 && b.items.length < 240; i += 1) {
      const a = r() * 6.283;
      const d = 120 + 560 * r() ** 0.8;
      let x = Math.cos(a) * d + 20;
      let z = Math.sin(a) * d;
      x = Math.round(x / 46) * 46 + (r() - 0.5) * 10;
      z = Math.round(z / 40) * 40 + (r() - 0.5) * 8;
      if (inSite(x, z, 22) || (z > 95 && z < 330 && Math.abs(x) < 300)) continue;
      if (b.items.some((q) => Math.abs(q.x - x) < 34 && Math.abs(q.z - z) < 26)) continue;
      const tall = r() < 0.32;
      const h = tall ? 36 + r() * 44 : 14 + r() * 18;
      const w = tall ? 17 + r() * 8 : 24 + r() * 18;
      b.add({
        x,
        z,
        y: 0,
        sx: w,
        sz: 14 + r() * 5,
        sy: Math.round(h / 3.2) * 3.2,
        ry: 0,
        color: tones[Math.floor(r() * tones.length)],
        vary: 0.12,
      });
      b.add({ x, z, y: Math.round(h / 3.2) * 3.2, sx: w * 0.4, sz: 6, sy: 2.6, color: '#b9b0a2' });
    }
    // деревья: сентябрь, жёлтые вперемешку с зелёными
    const crown = (this.crowns = new Kit(this.s, crownGeo(), instMat(this.U, { edge: false }), 700));
    const trunk = new Kit(this.s, new THREE.CylinderGeometry(0.5, 0.6, 1, 6), instMat(this.U, { edge: false }), 700);
    const leaf = ['#c99a22', '#b8872a', '#8f9a38', '#6f8a3a', '#d6ab38', '#a5b045'];
    const tree = (x, z, k = 1) => {
      const h = (3.4 + r() * 2.6) * k;
      trunk.add({ x, z, y: 0, sx: 0.28 * k, sz: 0.28 * k, sy: h * 0.6, color: '#7a6a58' });
      crown.add({
        x,
        z,
        y: h * 0.38,
        sx: h * 0.62,
        sz: h * 0.62,
        sy: h * 0.86,
        ry: r() * 6,
        color: leaf[Math.floor(r() * leaf.length)],
        vary: 0.25,
      });
    };
    for (let x = -240; x < 260; x += 8.5) {
      if (Math.abs(x - 78) > 9) {
        tree(x + r() * 2, 91.5 + r());
        if (x < -86 || x > 66) tree(x + r() * 2, 70.5 + r());
      }
    }
    for (let z = -170; z < 66; z += 9) {
      if (Math.abs(z + 95) > 8) {
        tree(68.5 + r(), z);
        tree(88 + r(), z + 3);
        tree(-97.5 + r(), z);
      }
    }
    for (let i = 0; i < 230; i += 1) {
      const x = -330 + r() * 660;
      const z = 98 + r() * 60;
      tree(x, z, 0.9 + r() * 0.5);
    }
    for (let i = 0; i < 130; i += 1) {
      const x = -420 + r() * 840;
      const z = -140 - r() * 220;
      if (!b.items.some((q) => Math.abs(q.x - x) < q.sx / 2 + 3 && Math.abs(q.z - z) < q.sz / 2 + 3)) tree(x, z, 1.1);
    }
    this.tree = tree;
    this.trunk = trunk;
    // горизонт: Байтерек и Хан Шатыр силуэтами
    const S = new Shape();
    const col = '#dfe3e6';
    S.cyl(5, 74, -330, 37, -640, col, { r2: 3.4, seg: 18 });
    for (let i = 0; i < 12; i += 1) {
      const a = (i / 12) * 6.283;
      S.beam(
        [-330 + Math.cos(a) * 9, 0, -640 + Math.sin(a) * 9],
        [-330 + Math.cos(a) * 3.6, 50, -640 + Math.sin(a) * 3.6],
        0.9,
        col,
      );
      S.beam(
        [-330 + Math.cos(a) * 3.6, 50, -640 + Math.sin(a) * 3.6],
        [-330 + Math.cos(a) * 15, 88, -640 + Math.sin(a) * 15],
        0.9,
        col,
      );
    }
    S.geo(new THREE.SphereGeometry(11, 24, 16), new THREE.Matrix4().makeTranslation(-330, 86, -640), '#e8b64a');
    S.geo(
      new THREE.ConeGeometry(74, 104, 40, 1, true),
      new THREE.Matrix4().makeTranslation(210, 52, -700).multiply(new THREE.Matrix4().makeShear(0, 0, 0.16, 0, 0, 0)),
      '#d5dfe4',
    );
    S.beam([214, 100, -700], [228, 146, -700], 1.6, col);
    this.s.add(new THREE.Mesh(S.build(), solidMat(this.U)));
  }

  yard() {
    const box = new THREE.BoxGeometry(1, 1, 1);
    const f = (this.fence = new Kit(this.s, box, instMat(this.U, { pattern: 'sheet', edge: false }), 60));
    const wall = (x0, z0, x1, z1) => {
      const n = Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 12);
      for (let i = 0; i < n; i += 1) {
        const a = (i + 0.5) / n;
        f.add({
          x: x0 + (x1 - x0) * a,
          z: z0 + (z1 - z0) * a,
          y: 0,
          sx: x1 !== x0 ? Math.abs(x1 - x0) / n - 0.15 : 0.12,
          sz: z1 !== z0 ? Math.abs(z1 - z0) / n - 0.15 : 0.12,
          sy: 2.4,
          color: i % 4 === 1 ? Y : '#e9e7e1',
        });
      }
    };
    wall(-84, 62, 6, 62);
    wall(24, 62, 56, 62);
    wall(56, 62, 56, -36);
    wall(-84, 62, -84, -36);
    wall(-84, -36, 56, -36);
    wall(98, -6, 128, -6);
    wall(144, -6, 170, -6);
    wall(98, -6, 98, -78);
    const c = new Kit(this.s, box, instMat(this.U, { edge: false }), 420);
    this.stuff = c;
    const add = (o) => c.add(o);
    const g = (this.officeGlass = new Kit(this.s, box, instMat(this.U, { lit: true, edge: false }), 60, {
      cast: false,
    }));
    for (let l = 0; l < 2; l += 1)
      for (let i = 0; i < 4; i += 1) {
        const x = -76 + i * 6.4;
        const z = 50;
        add({ x, z, y: 0.2 + l * 2.75, sx: 6.1, sy: 2.6, sz: 2.6, color: (i + l) % 3 === 0 ? Y : '#f1efe9' });
        add({ x, z, y: 0.2 + l * 2.75 + 2.6, sx: 6.2, sy: 0.12, sz: 2.8, color: '#55524d' });
        g.add({ x: x - 1.2, z: z + 1.32, y: 1.05 + l * 2.75, sx: 1.6, sy: 1.1, sz: 0.06, color: '#7f9fb0', pat: 1 });
        add({ x: x + 1.6, z: z + 1.33, y: 0.2 + l * 2.75, sx: 0.95, sy: 2.05, sz: 0.06, color: '#6b6963' });
      }
    add({ x: -66.4, z: 52.2, y: 2.75, sx: 25.6, sy: 0.12, sz: 1.5, color: '#8c8982' });
    for (let i = 0; i < 9; i += 1)
      add({ x: -51.4 + i * 0.32, z: 52.2, y: 0.2 + (8 - i) * 0.31, sx: 0.34, sy: 0.08, sz: 1.2, color: '#8c8982' });
    // склад у ворот: блоки, арматура, доски, песок
    this.pallets = [];
    for (let i = 0; i < 5; i += 1)
      for (let k = 0; k < 3; k += 1) {
        if (r5(i, k)) continue;
        const x = 40.5 + i * 2.6;
        const z = 45 + k * 2.6;
        add({ x, z, y: 0, sx: 1.9, sy: 0.16, sz: 1.7, color: '#b98c55' });
        this.school.walls.add({ x, z, y: 0.16, sx: 1.8, sy: 1.7, sz: 1.6, color: '#f3eee3', vary: 0.06 });
      }
    for (let i = 0; i < 26; i += 1)
      add({
        x: 46 + this.r() * 1.8,
        z: 26,
        y: 0.1 + (i % 5) * 0.11,
        sx: 0.09,
        sy: 0.09,
        sz: 11.5,
        color: '#8a5238',
        vary: 0.3,
      });
    for (let i = 0; i < 7; i += 1)
      add({ x: 50.6, z: 22 + i * 0.02, y: 0.1 + i * 0.17, sx: 2.2, sy: 0.15, sz: 6, color: '#d1a566', vary: 0.2 });
    const cone = new Kit(this.s, new THREE.ConeGeometry(0.5, 1, 28), instMat(this.U, { edge: false }), 8);
    cone.add({ x: -30, z: 47, y: -0.2, sx: 12, sy: 3.7, sz: 10, color: '#d9b884' });
    cone.add({ x: -20.5, z: 50, y: -0.2, sx: 9, sy: 2.7, sz: 8, color: '#a9a39a' });
    this.cone = cone;
    for (let i = 0; i < 11; i += 1)
      add({ x: 15, z: 58 - i * 3.05, y: 0, sx: 6.4, sy: 0.14, sz: 2.95, color: '#b7b1a6', vary: 0.12 });
    this.gate = [15, 62];
    function r5(i, k) {
      return i === 4 && k === 2;
    }
    // заявка прораба: полупрозрачные поддоны у ворот
    const gm = new THREE.MeshBasicMaterial({ color: '#ffab00', transparent: true, opacity: 0.0, depthWrite: false });
    this.want = new THREE.InstancedMesh(box, gm, 40);
    this.want.count = 0;
    this.want.renderOrder = 12;
    this.want.frustumCulled = false;
    this.s.add(this.want);
  }
  /** Сколько поддонов ждём завтра. */
  order(n) {
    const k = Math.min(40, Math.round(n || 0));
    if (k === this.want.userData.n) return;
    this.want.userData.n = k;
    const m = new THREE.Matrix4();
    for (let i = 0; i < k; i += 1) {
      m.compose(
        new THREE.Vector3(22.5 + (i % 5) * 2.5, 0.95 + Math.floor(i / 10) * 1.9, 52 + Math.floor((i % 10) / 5) * 2.4),
        new THREE.Quaternion(),
        new THREE.Vector3(1.8, 1.6, 1.6),
      );
      this.want.setMatrixAt(i, m);
    }
    this.want.count = k;
    this.want.instanceMatrix.needsUpdate = true;
    if (k)
      this.stage.tween(
        0.7,
        (e) => {
          this.want.material.opacity = 0.55 * e;
        },
        ease.out,
      );
    else this.want.material.opacity = 0;
  }

  makeCrane(x, z, h, jib, phase) {
    const S = new Shape();
    const lat = (a, b, w, step, col) => {
      const ax = a[1] !== b[1] ? 'y' : 'x';
      const n = Math.round(Math.abs(ax === 'y' ? b[1] - a[1] : b[0] - a[0]) / step);
      const pt = (i, u, v) =>
        ax === 'y'
          ? [a[0] + u * w, a[1] + ((b[1] - a[1]) * i) / n, a[2] + v * w]
          : [a[0] + ((b[0] - a[0]) * i) / n, a[1] + u * w, a[2] + v * w];
      return { n, pt, col };
    };
    const mast = lat([0, 0, 0], [0, h, 0], 0.85, 2.4);
    const q = [
      [-1, -1],
      [1, -1],
      [1, 1],
      [-1, 1],
    ];
    for (const [u, v] of q) S.beam(mast.pt(0, u, v), mast.pt(mast.n, u, v), 0.2, Y);
    for (let i = 0; i < mast.n; i += 1)
      for (let k = 0; k < 4; k += 1) {
        const a = q[k];
        const b = q[(k + 1) % 4];
        S.beam(mast.pt(i, ...a), mast.pt(i, ...b), 0.09, Y);
        S.beam(mast.pt(i, ...(i % 2 ? a : b)), mast.pt(i + 1, ...(i % 2 ? b : a)), 0.09, Y);
      }
    S.box(5.4, 0.9, 5.4, 0, 0.45, 0, '#9d978c');
    const mat = solidMat(this.U);
    const base = new THREE.Mesh(S.build(), mat);
    base.position.set(x, 0, z);
    base.castShadow = base.receiveShadow = true;
    this.s.add(base);
    const T = new Shape();
    const L = 5.2;
    const tri = (i, n, x0, x1, w, hh) => {
      const X = x0 + ((x1 - x0) * i) / n;
      return [
        [X, 0, -w],
        [X, 0, w],
        [X, hh, 0],
      ];
    };
    const boom = (x0, x1, w, hh) => {
      const n = Math.round(Math.abs(x1 - x0) / 2.4);
      for (let k = 0; k < 3; k += 1) T.beam(tri(0, n, x0, x1, w, hh)[k], tri(n, n, x0, x1, w, hh)[k], 0.17, Y);
      for (let i = 0; i < n; i += 1) {
        const a = tri(i, n, x0, x1, w, hh);
        const b = tri(i + 1, n, x0, x1, w, hh);
        T.beam(a[0], b[2], 0.075, Y);
        T.beam(a[1], b[2], 0.075, Y);
        T.beam(a[2], b[0], 0.075, Y);
        T.beam(a[2], b[1], 0.075, Y);
        T.beam(a[0], b[1], 0.075, Y);
      }
    };
    boom(1.2, jib, 0.75, 1.25);
    boom(-1.2, -14, 0.75, 0.9);
    T.box(2.3, 1.5, 2.3, 0, -0.75, 0, Y);
    T.box(1.5, 2.1, 1.7, 1.2, -1.2, 1.8, '#f4f2ec');
    T.box(0.1, 1.2, 1.5, 1.98, -0.9, 1.8, '#4d6472');
    for (const d of [
      [-0.6, -0.6],
      [0.6, -0.6],
      [0.6, 0.6],
      [-0.6, 0.6],
    ])
      T.beam([d[0], 0, d[1]], [0, L + 1.4, 0], 0.15, Y);
    T.beam([0, L + 1.4, 0], [jib * 0.62, 1.25, 0], 0.07, '#5b5751');
    T.beam([0, L + 1.4, 0], [-12.6, 0.9, 0], 0.09, '#5b5751');
    T.box(3.2, 2.7, 1.7, -12.4, -0.9, 0, '#8f897e');
    T.box(4.2, 1.3, 0.12, -8.2, 1.5, 0.85, '#f4f2ec');
    const top = new THREE.Mesh(T.build(), mat);
    top.castShadow = true;
    const g = new THREE.Group();
    g.position.set(x, h + 1.4, z);
    g.rotation.y = phase;
    g.add(top);
    this.s.add(g);
    const cable = new THREE.Mesh(
      new THREE.BoxGeometry(0.09, 1, 0.09),
      new THREE.MeshBasicMaterial({ color: '#3c3934' }),
    );
    const K = new Shape();
    K.box(0.5, 0.8, 0.5, 0, 0, 0, Y);
    K.box(2.6, 1.3, 1.2, 0, -2.2, 0, '#efe9dc');
    K.beam([0, -0.3, 0], [-1.2, -1.5, 0.5], 0.05, '#3c3934');
    K.beam([0, -0.3, 0], [1.2, -1.5, -0.5], 0.05, '#3c3934');
    const hook = new THREE.Mesh(K.build(), solidMat(this.U));
    hook.castShadow = true;
    g.add(cable, hook);
    const lamp = new THREE.Mesh(
      new THREE.SphereGeometry(0.42, 10, 8),
      new THREE.MeshBasicMaterial({ color: '#ff3018' }),
    );
    lamp.position.set(0, L + 1.9, 0);
    const lamp2 = lamp.clone();
    lamp2.position.set(jib, 1.6, 0);
    g.add(lamp, lamp2);
    const c = { base, g, hook, mat, stop: 0, t: phase * 20, k: 1, h, jib, x, z };
    this.stage.movers.push((t, dt) => {
      c.k += ((c.stop ? 0 : 1) - c.k) * Math.min(1, dt * 1.6);
      c.t += dt * c.k;
      const a = c.t * 0.11;
      g.rotation.y = phase + 0.95 * Math.sin(a) + 0.25 * Math.sin(a * 2.3);
      const trolley = jib * (0.46 + 0.28 * Math.sin(a * 1.7));
      const len = 9 + (h - 20) * (0.5 + 0.42 * Math.sin(a * 2.1 + 1));
      const sway = c.stop ? Math.sin(t * 1.7) * 0.1 : Math.sin(t * 1.1) * 0.015;
      hook.position.set(trolley + sway * len, -len, sway * len * 0.4);
      hook.rotation.y = a * 2;
      cable.position.set(trolley + (sway * len) / 2, -len / 2, 0);
      cable.scale.y = len;
      cable.rotation.z = sway;
      const on = Math.sin(t * 3) > 0 ? 1 : 0.25;
      lamp.material.color.setRGB(1.6 * on * (0.3 + this.U.uNight.value), 0.12 * on, 0.05);
    });
    return c;
  }
  /** Кран встал: подсветить и остановить. */
  craneStop(on) {
    const c = this.crane;
    if (!!c.stop === !!on) return;
    c.stop = on ? 1 : 0;
    const g = c.mat.userData.glow;
    c.mat.userData.hue.value = 1;
    const a = g.value;
    this.stage.tween(
      0.6,
      (e) => {
        g.value = a + ((on ? 0.75 : 0) - a) * e;
      },
      ease.out,
    );
  }
  orderPoint() {
    return [27.5, 2.6, 53];
  }
  cranePoint() {
    return [this.crane.x, this.crane.h + 5, this.crane.z];
  }

  machines() {
    const mk = (S) => {
      const m = new THREE.Mesh(S.build(), solidMat(this.U));
      m.castShadow = m.receiveShadow = true;
      this.s.add(m);
      return m;
    };
    const wheels = (S, xs, w, r = 0.52) => {
      for (const x of xs) for (const s of [-1, 1]) S.cyl(r, 0.34, x, r, s * w, '#25241f', { axis: 'z', seg: 16 });
    };
    this.mixers = [];
    for (let i = 0; i < 3; i += 1) {
      const S = new Shape();
      S.box(8.6, 0.35, 2.3, 0, 0.95, 0, '#3e3b36');
      S.box(2.0, 2.1, 2.45, 3.6, 2.0, 0, i === 1 ? '#e9e5dc' : Y);
      S.box(0.12, 0.85, 2.1, 4.63, 2.45, 0, '#3d5260');
      S.box(1.4, 0.8, 2.47, 3.75, 2.5, 0, '#3d5260');
      S.box(0.7, 1.5, 1.9, -3.5, 1.85, 0, '#8d887e');
      wheels(S, [3.2, -1.3, -2.6], 1.08);
      const m = mk(S);
      const D = new Shape();
      D.cyl(1.25, 2.6, 0, 0, 0, '#efeae0', { axis: 'x', seg: 20 });
      D.geo(
        new THREE.CylinderGeometry(0.62, 1.25, 1.9, 20),
        new THREE.Matrix4().makeTranslation(-2.2, 0, 0).multiply(new THREE.Matrix4().makeRotationZ(Math.PI / 2)),
        '#efeae0',
      );
      D.geo(
        new THREE.CylinderGeometry(1.25, 0.8, 0.9, 20),
        new THREE.Matrix4().makeTranslation(1.7, 0, 0).multiply(new THREE.Matrix4().makeRotationZ(Math.PI / 2)),
        '#efeae0',
      );
      D.box(4.0, 0.16, 0.5, -0.2, 1.22, 0, Y);
      D.box(4.0, 0.16, 0.5, -0.2, -1.22, 0, Y);
      const d = new THREE.Mesh(D.build(), solidMat(this.U));
      d.position.set(-0.4, 2.55, 0);
      d.rotation.z = 0.16;
      d.castShadow = true;
      m.add(d);
      this.mixers.push({ m, d });
    }
    const P = new Shape();
    P.box(9.6, 0.4, 2.4, 0, 1.0, 0, '#3e3b36');
    P.box(2.0, 2.2, 2.45, 4.2, 2.1, 0, '#f1eee7');
    P.box(0.12, 0.9, 2.1, 5.23, 2.55, 0, '#3d5260');
    P.box(5.5, 0.9, 2.2, -1.4, 1.65, 0, '#d8482a');
    wheels(P, [3.9, -1.7, -3.0], 1.1);
    for (const [x, z] of [
      [1.6, 3.2],
      [1.6, -3.2],
      [-4, 2.8],
      [-4, -2.8],
    ]) {
      P.beam([x, 1.4, 0], [x, 1.4, z], 0.22, '#d8482a');
      P.beam([x, 1.4, z], [x, 0, z], 0.18, '#8d887e');
    }
    P.beam([1.4, 2.0, 0], [-1, 15, 0], 0.42, '#e9e5dc');
    P.beam([-1, 15, 0], [9.5, 19.5, 0], 0.34, '#e9e5dc');
    P.beam([9.5, 19.5, 0], [17, 14.6, 0], 0.27, '#e9e5dc');
    P.beam([17, 14.6, 0], [17.4, 9.4, 0], 0.2, '#2f2d29');
    this.pump = mk(P);
    this.pump.position.set(-12, 0, 6);
    this.pump.rotation.y = 1.18;
    const way = [
      [150, 83.5],
      [15, 83.5],
      [15, 62],
      [15, 34],
      [4, 30],
      [-3, 22],
    ];
    const path = new THREE.CatmullRomCurve3(
      way.map(([x, z]) => new THREE.Vector3(x, 0, z)),
      false,
      'catmullrom',
      0.12,
    );
    const go = (o, u) => {
      const p = path.getPointAt(u);
      const d = path.getTangentAt(u);
      o.position.copy(p);
      o.rotation.y = Math.atan2(-d.z, d.x);
    };
    go(this.mixers[2].m, 0.985);
    this.stage.movers.push((t, dt) => {
      this.mixers.forEach((q, i) => {
        q.d.rotation.x += dt * 1.9;
        if (i < 2 && !this.finished) {
          const c = (t * 0.021 + i * 0.5) % 1;
          const u = c < 0.5 ? ease.inOut(c * 2) * 0.93 : ease.inOut((1 - c) * 2) * 0.93;
          go(q.m, u);
          if (c > 0.5) q.m.rotation.y += Math.PI;
          q.m.visible = u > 0.02;
        }
      });
    });
    this.cars = new Kit(this.s, new THREE.BoxGeometry(1, 1, 1), instMat(this.U, { edge: false }), 80);
    const cc = ['#f1efea', '#2f3336', '#b9bcbd', '#8c2f22', '#38506a', '#d9d4c8'];
    const car = (x, z, a) => {
      const c = cc[Math.floor(this.r() * cc.length)];
      this.cars.add({ x, z, y: 0.32, sx: 4.4, sy: 0.72, sz: 1.8, ry: a, color: c });
      this.cars.add({ x, z, y: 1.0, sx: 2.4, sy: 0.6, sz: 1.6, ry: a, color: '#28323a' });
    };
    for (let i = 0; i < 22; i += 1) car(-190 + i * 13 + this.r() * 5, i % 2 ? 77.4 : 84, 0);
    for (let i = 0; i < 5; i += 1) car(-74 + i * 2.9, 57.4, Math.PI / 2);
  }

  people() {
    const body = new THREE.CapsuleGeometry(0.5, 0.9, 3, 8);
    body.scale(1, 1 / 1.9, 1);
    const head = new THREE.SphereGeometry(0.5, 10, 8);
    const m = instMat(this.U, { edge: false });
    this.bodies = new Kit(this.s, body, m, 160);
    this.heads = new Kit(this.s, head, m, 160);
    this.men = [];
    const vest = ['#ff8a1c', '#ffb31a', '#e6e02a', '#ff7a2a'];
    const r = this.r;
    const man = (x, y, z, o = {}) => {
      const c = o.color || vest[Math.floor(r() * vest.length)];
      const legs = this.bodies.add({ x, y, z, sx: 0.44, sy: 1.02, sz: 0.36, color: '#3b4452' });
      const b = this.bodies.add({ x, y: y + 0.72, z, sx: 0.56, sy: 0.86, sz: 0.42, color: c });
      const hd = this.heads.add({
        x,
        y: y + 1.46,
        z,
        sx: 0.36,
        sy: 0.38,
        sz: 0.36,
        color: r() < 0.2 ? '#f3f1ec' : '#ffcf33',
      });
      const q = {
        ids: [
          [this.bodies, legs, 0],
          [this.bodies, b, 0.72],
          [this.heads, hd, 1.46],
        ],
        x,
        y,
        z,
        a: r() * 6.28,
        sp: 0.35 + r() * 0.5,
        rad: o.rad ?? 1.6,
        t: r() * 30,
        on: o.on ?? 1,
        ...o,
      };
      this.men.push(q);
      return q;
    };
    const on = (id, f, n, o = {}) => {
      const b = BLOCKS[id];
      for (let i = 0; i < n; i += 1)
        man(b.x + (r() - 0.5) * (b.w - 3), P0 + (f - 1) * b.sto, b.z + (r() - 0.5) * (b.d - 4), o);
    };
    on('А', 3, 5);
    on('В', 2, 6);
    on('В', 3, 6);
    on('спортзал', 1, 5);
    on('башня', 11, 9);
    on('башня', 7, 5);
    on('Б', 3, 3);
    for (let i = 0; i < 9; i += 1) man(-10 + r() * 40, 0, 32 + r() * 20, { rad: 5 });
    for (let i = 0; i < 5; i += 1) man(-62 + r() * 14, 0, 55 + r() * 3, { rad: 2.5, color: '#f3f1ec' });
    this.crew = [];
    const B = BLOCKS['Б'];
    for (let i = 0; i < 24; i += 1) {
      const side = i % 2 ? 1 : -1;
      const q = man(B.x + side * (B.w / 2 - 1.9 - r()), P0 + H, B.z - B.d / 2 + 5 + ((i * 2.05) % (B.d - 8)), {
        on: 0,
        rad: 0.5,
        color: '#ff8a1c',
      });
      this.crew.push(q);
    }
    this.stage.movers.push((t) => {
      if (this.finished && !this.kids) return;
      for (const q of this.men) {
        if (!q.on && !q.was) continue;
        const a = t * q.sp * 0.6 + q.a;
        const x = q.x + Math.cos(a) * q.rad;
        const z = q.z + Math.sin(a * 0.8) * q.rad;
        const bob = Math.abs(Math.sin(t * 5 * q.sp + q.a)) * 0.05;
        for (const [k, i, dy] of q.ids) {
          const o = k.items[i];
          o.x = x;
          o.z = z;
          o.y = q.y + dy + bob;
          o.ry = -a;
          o.on = q.on;
          k.put(i);
        }
        q.was = q.on;
      }
    });
  }
  /** Бригада на этаже: сколько людей назвал прораб, столько и вышло. */
  crewTo(n, id = 'Б', f = 2) {
    const b = BLOCKS[id];
    this.crew.forEach((q, i) => {
      const want = i < n ? 1 : 0;
      const side = i % 2 ? 1 : -1;
      const alongZ = b.d > b.w;
      const u = 5 + ((i * 2.05) % ((alongZ ? b.d : b.w) - 8));
      if (!q.on || q.home !== `${id}${f}`) {
        q.x = alongZ ? b.x + side * (b.w / 2 - 2.2) : b.x - b.w / 2 + u;
        q.z = alongZ ? b.z - b.d / 2 + u : b.z + side * (b.d / 2 - 2.2);
        q.y = P0 + (f - 1) * b.sto;
        q.home = `${id}${f}`;
      }
      if (q.want === want) return;
      q.want = want;
      const a = q.on;
      this.stage.tween(
        0.45,
        (e) => {
          q.on = Math.max(0, a + (want - a) * e);
        },
        want ? ease.land : ease.out,
        want ? i * 0.07 : 0,
      );
    });
  }

  /** Прожекторы стройки и пятна света на земле: видны в сумерках. */
  lamps() {
    const S = new Shape();
    this.spots = [];
    const m = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uNight: this.U.uNight },
      vertexShader:
        'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader:
        'varying vec2 vUv; uniform float uNight; void main(){ float d = length(vUv - 0.5) * 2.0; float a = pow(max(0.0, 1.0 - d), 1.9); gl_FragColor = vec4(vec3(1.0, 0.72, 0.40) * a * uNight * 0.42, 1.0); }',
    });
    for (const [x, z, s] of [
      [-46, 40, 60],
      [16, 44, 62],
      [50, 4, 56],
      [2, 2, 52],
      [-84, 12, 50],
      [120, -14, 64],
      [160, -44, 60],
    ]) {
      S.beam([x, 0, z], [x, 13, z], 0.26, '#77736b');
      S.box(2.2, 0.8, 0.5, x, 13.2, z, '#3a3833');
      const p = new THREE.Mesh(new THREE.PlaneGeometry(s, s), m);
      p.rotation.x = -Math.PI / 2;
      p.position.set(x, 0.12, z);
      p.renderOrder = 2;
      this.s.add(p);
      const b = new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.6, 0.66), new THREE.MeshBasicMaterial({ color: '#fff' }));
      b.position.set(x, 13.2, z);
      this.s.add(b);
      this.spots.push(b);
      this.gone.push(b);
    }
    const L = new THREE.Mesh(S.build(), solidMat(this.U));
    L.castShadow = true;
    this.s.add(L);
    this.gone.push(L);
    this.glows = [
      [14, 11, 30],
      [44, 12, 10],
      [-46, 11, 34],
      [118, 14, -14],
    ].map(([x, y, z]) => {
      const l = new THREE.PointLight('#ffc07a', 0, 78, 1.35);
      l.position.set(x, y, z);
      this.s.add(l);
      return l;
    });
    this.stage.movers.push(() => {
      const g = this.finished ? 0.25 : 1;
      for (const l of this.glows) l.intensity = 150 * this.U.uNight.value * g;
      const n = this.U.uNight.value;
      for (const b of this.spots) b.material.color.setRGB(0.5 + 3.2 * n, 0.5 + 2.5 * n, 0.5 + 1.6 * n);
    });
  }

  /** Двор готовой школы: стадион, площадка, деревья. До финала спрятан под землёй. */
  playground() {
    const g = (this.park = new THREE.Group());
    g.position.y = -3;
    g.visible = false;
    const flat = (geo, color, x, y, z) => {
      const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color }));
      m.rotation.x = -Math.PI / 2;
      m.position.set(x, y, z);
      m.receiveShadow = true;
      m.material.fog = false;
      g.add(m);
      return m;
    };
    const oval = (a, b) => {
      const s = new THREE.Shape();
      s.absellipse(0, 0, a, b, 0, Math.PI * 2);
      return s;
    };
    const ring = oval(11.5, 23);
    ring.holes.push(oval(6.6, 17.5));
    flat(new THREE.ShapeGeometry(ring, 48), '#c4552f', 66, 0.16, 4);
    flat(new THREE.ShapeGeometry(oval(6.5, 17.4), 48), '#5d8a34', 66, 0.15, 4);
    flat(new THREE.PlaneGeometry(15, 24), '#3f7f9c', 46, 0.15, 44);
    const l = (w, d, x, z) => flat(new THREE.PlaneGeometry(w, d), '#f4f1ea', x, 0.19, z);
    l(13.6, 0.14, 46, 33);
    l(13.6, 0.14, 46, 55);
    l(0.14, 22, 39.2, 44);
    l(0.14, 22, 52.8, 44);
    l(13.6, 0.12, 46, 44);
    const S = new Shape();
    for (const s of [-1, 1]) {
      S.beam([46, 0, 44 + s * 11.6], [46, 3.3, 44 + s * 11.6], 0.2, '#e9e5dc');
      S.box(1.9, 1.1, 0.1, 46, 3.4, 44 + s * 11.3, '#ffffff');
    }
    S.box(13.5, 0.4, 4.2, 0, 4.1, -5.2, '#f0b84e');
    {
      const c = document.createElement('canvas');
      c.width = 1024;
      c.height = 128;
      const x = c.getContext('2d');
      x.fillStyle = '#20242b';
      x.fillRect(0, 0, 1024, 128);
      x.fillStyle = '#ffd36b';
      x.font = '700 88px Head, Arial, sans-serif';
      x.textAlign = 'center';
      x.textBaseline = 'middle';
      x.fillText('МЕКТЕП  ·  ШКОЛА', 512, 68);
      const tx = new THREE.CanvasTexture(c);
      tx.anisotropy = 8;
      tx.colorSpace = THREE.SRGBColorSpace;
      const sg = new THREE.Mesh(
        new THREE.PlaneGeometry(17, 2.125),
        new THREE.MeshBasicMaterial({ map: tx, transparent: true, fog: false }),
      );
      sg.position.set(0, 12.98, -6.62);
      g.add(sg);
    }
    for (const x of [-6, -2, 2, 6]) S.beam([x, 0, -3.6], [x, 4, -3.6], 0.28, '#f7f3ea');
    for (let i = 0; i < 6; i += 1) {
      S.box(2.2, 0.14, 0.6, (i % 2 ? 1 : -1) * 7.2, 0.5, 10 + i * 8, '#b98a54');
      S.box(2.0, 0.42, 0.12, (i % 2 ? 1 : -1) * 7.2, 0.22, 10 + i * 8, '#77736b');
    }
    for (const x of [-3, 0, 3]) {
      S.beam([x, 0, 60], [x, 9.5, 60], 0.14, '#d8d4cc');
      S.box(2.6, 1.5, 0.05, x + 1.35, 8.6, 60, x ? '#f0b84e' : '#35a0c4');
    }
    const m = new THREE.Mesh(S.build(), solidMat(this.U));
    m.castShadow = true;
    g.add(m);
    this.s.add(g);
  }
  /** Стройка уезжает, двор появляется. */
  finish({ instant = false } = {}) {
    if (this.finished) return;
    this.finished = true;
    const st = this.stage;
    const run = (d, fn, delay = 0) => (instant ? fn(1) : st.tween(d, fn, ease.inOut, delay));
    this.order(0);
    this.craneStop(false);
    for (const k of [this.fence, this.stuff, this.cone, this.officeGlass]) {
      const it = k.items.map((o) => o.y);
      run(
        1.4,
        (e) => {
          it.forEach((y, i) => {
            k.items[i].y = y - 7 * e;
            k.items[i].on = e > 0.99 ? 0 : 1;
            k.put(i);
          });
        },
        0.2,
      );
    }
    for (const p of this.school.walls.items.filter((o) => o.z > 40 && o.x > 38)) {
      p.on = 0;
    }
    this.school.walls.items.forEach((_, i) => this.school.walls.put(i));
    for (const c of [this.crane, this.crane2])
      run(
        2.4,
        (e) => {
          c.g.position.y = c.h + 1.4 + 90 * e * e;
          c.base.position.y = -(c.h + 4) * e;
          if (e >= 1) {
            c.g.visible = c.base.visible = false;
          }
        },
        0.3,
      );
    for (const o of [...this.gone, this.pump, ...this.mixers.map((q) => q.m)])
      run(
        0.9,
        (e) => {
          o.position.y -= 0.0001;
          if (e >= 1) o.visible = false;
        },
        0.4,
      );
    for (const q of this.men) q.on = 0;
    for (const q of this.men)
      for (const [k, i] of q.ids) {
        k.items[i].on = 0;
        k.put(i);
      }
    run(
      3.2,
      (e) => {
        this.U.uDone.value = e * 1.5;
      },
      0.3,
    );
    this.park.visible = true;
    run(
      1.2,
      (e) => {
        this.park.position.y = -3 + 3 * e;
      },
      1.6,
    );
    const r = rng(9);
    for (const x of [-11, 11])
      for (let i = 0; i < 6; i += 1) {
        this.tree(x + r() - 0.5, 8 + i * 9, 0.95);
        this.grow([this.crowns, this.trunk], instant, 1.8 + r());
      }
    for (let i = 0; i < 16; i += 1) {
      this.tree(-80 + r() * 46, 58 + r() * 3, 0.9);
      this.grow([this.crowns, this.trunk], instant, 1.8 + r());
    }
    const col = ['#d8482a', '#2f7fb0', '#f0b84e', '#5d8a34', '#f3f1ec', '#7a4fa0'];
    const q = this.men;
    q.forEach((k, i) => {
      k.x = -10 + r() * 20;
      k.z = 4 + r() * 58;
      k.y = 0.05;
      k.rad = 1 + r() * 4;
      k.sp = 0.7 + r() * 0.9;
      if (i % 6 === 0) {
        k.x = 41 + r() * 10;
        k.z = 35 + r() * 18;
      }
      this.bodies.tint(k.ids[1][1], col[i % col.length]);
      this.heads.tint(k.ids[2][1], i % 3 ? '#3a2c22' : '#5a3d28');
    });
    const come = () => {
      this.kids = true;
      q.slice(0, 54).forEach((k, i) => {
        if (instant) k.on = 0.86;
        else
          st.tween(
            0.5,
            (e) => {
              k.on = 0.86 * e;
            },
            ease.land,
            i * 0.05,
          );
      });
    };
    if (instant) come();
    else st.tween(0.01, () => {}, ease.lin, 3.4, come);
  }
  grow(kits, instant, delay) {
    for (const k of kits) {
      const i = k.items.length - 1;
      if (instant) continue;
      k.items[i].on = 0;
      k.put(i);
      this.stage.tween(
        0.8,
        (e) => {
          k.items[i].on = e;
          k.put(i);
        },
        ease.land,
        delay,
      );
    }
  }
}
