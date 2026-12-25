// Документы дня в воздухе над стройкой: прилетают, встают стеной, сверяются и расходятся по местам.
import * as THREE from 'three';
import { rng } from './stage/kit.js';
import { ease } from './stage/stage.js';

const RATIO = 340 / 256;
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const TONE = { none: [0, 0, 0, 0], ok: [0.05, 0.55, 0.28, 1], bad: [1.0, 0.09, 0.03, 1], ask: [1.0, 0.62, 0.02, 1] };

const VERT = /* glsl */ `
  attribute vec3 aCell; attribute vec4 aTone; varying vec2 vUv, vCell; varying vec4 vTone; varying float vL; uniform float uTime; uniform vec3 uSunDir;
  void main() {
    vUv = uv; vCell = aCell.xy; vTone = aTone; vec3 p = position; float w = 0.012 + 0.05 * aCell.z;
    float a = p.x * 3.4 + p.y * 1.7 + uTime * (1.3 + 5.0 * aCell.z) + aCell.x * 2.1 + aCell.y * 1.3; p.z += sin(a) * w - 0.05 * p.x * p.x;
    vec3 n = normalize(vec3(-cos(a) * w * 3.4 + 0.1 * p.x, -cos(a) * w * 1.7, 1.0)); mat3 m = mat3(instanceMatrix);
    vL = dot(normalize(m * n), uSunDir); gl_Position = projectionMatrix * viewMatrix * instanceMatrix * vec4(p, 1.0);
  }`;
const FRAG = /* glsl */ `
  varying vec2 vUv, vCell; varying vec4 vTone; varying float vL; uniform sampler2D tAtlas; uniform vec2 uGrid; uniform float uNight;
  void main() {
    vec2 q = gl_FrontFacing ? vUv : vec2(1.0 - vUv.x, vUv.y); vec3 c = texture2D(tAtlas, (vCell + q) / uGrid).rgb; if (!gl_FrontFacing) c = mix(vec3(0.88, 0.87, 0.84), c, 0.12);
    float l = gl_FrontFacing ? vL : -vL; c *= mix(0.72, 1.06, smoothstep(-0.5, 0.8, l)) * mix(1.0, 0.8, uNight);
    vec2 e = min(vUv, 1.0 - vUv) * vec2(1.0, ${RATIO.toFixed(4)}); c *= 0.8; float b = 1.0 - smoothstep(0.030, 0.036, min(e.x, e.y)); c = mix(c, vTone.rgb, b * vTone.a);
    gl_FragColor = vec4(c, 1.0);
  }`;

export class Papers {
  constructor(stage, grid, count, url) {
    this.stage = stage;
    this.n = count;
    const geo = new THREE.PlaneGeometry(1, RATIO, 6, 8);
    this.cell = new Float32Array(count * 3);
    this.tone = new Float32Array(count * 4);
    const tex = new THREE.TextureLoader().load(url);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    this.tex = tex;
    const mat = new THREE.ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: FRAG,
      side: THREE.DoubleSide,
      uniforms: {
        tAtlas: { value: tex },
        uGrid: { value: new THREE.Vector2(grid.cols, grid.rows) },
        uTime: stage.U.uTime,
        uNight: stage.U.uNight,
        uSunDir: stage.U.uSunDir,
      },
    });
    for (let i = 0; i < count; i += 1)
      this.cell.set([i % grid.cols, grid.rows - 1 - Math.floor(i / grid.cols), 0], i * 3);
    geo.setAttribute('aCell', new THREE.InstancedBufferAttribute(this.cell, 3));
    geo.setAttribute('aTone', new THREE.InstancedBufferAttribute(this.tone, 4));
    this.mesh = new THREE.InstancedMesh(geo, mat, count);
    this.mesh.frustumCulled = false;
    this.mesh.castShadow = true;
    this.mesh.visible = false;
    stage.scene.add(this.mesh);
    const r = rng(77);
    this.seat = Array.from({ length: count }, (_, i) => i)
      .map((i) => [r(), i])
      .sort((a, b) => a[0] - b[0])
      .map((x) => x[1]); // фото, PDF и Excel вперемешку
    this.items = Array.from({ length: count }, (_, i) => ({
      i,
      p: V(),
      from: V(),
      to: V(),
      mid: V(),
      s: 0,
      s0: 0,
      s1: 0,
      tilt: (r() - 0.5) * 0.09,
      turn: 0,
      t0: 0,
      dur: 1,
      go: false,
      rnd: r(),
      pulse: 0,
    }));
    stage.movers.push((t) => this.frame(t));
  }

  /** Система координат кадра, к которому летит камера: чтобы расставить листы перед зрителем. */
  view() {
    const c = this.stage.camT;
    const sp = Math.sin(c.pol);
    const eye = V(
      c.tx + c.r * sp * Math.sin(c.az),
      Math.max(1.7, c.ty + c.r * Math.cos(c.pol)),
      c.tz + c.r * sp * Math.cos(c.az),
    );
    const f = V(c.tx, c.ty, c.tz).sub(eye).normalize();
    const right = V()
      .crossVectors(f, V(0, 1, 0))
      .normalize();
    const up = V().crossVectors(right, f);
    const th = Math.tan((this.stage.camera.fov * Math.PI) / 360);
    const as = 16 / 9;
    // x, y: доли экрана от центра (−1…1), d: расстояние от камеры
    return (x, y, d) =>
      eye
        .clone()
        .addScaledVector(f, d)
        .addScaledVector(right, (x - c.sx * 2) * th * as * d)
        .addScaledVector(up, (y - c.sy * 2) * th * d);
  }

  /** Перелёт листа: к точке to, размером s, с дугой. */
  fly(i, to, s, { delay = 0, dur = 1.1, arc = 6, instant = false } = {}) {
    const o = this.items[i];
    o.from.copy(o.p);
    o.to.copy(to);
    o.mid
      .copy(o.from)
      .lerp(to, 0.5)
      .add(V((o.rnd - 0.5) * arc, arc * (0.6 + o.rnd * 0.7), (0.5 - o.rnd) * arc));
    o.s0 = o.s;
    o.s1 = s;
    o.t0 = this.stage.t + delay;
    o.dur = dur;
    o.go = true;
    if (instant) {
      o.p.copy(to);
      o.s = s;
      o.go = false;
      this.dirty = true;
    }
    this.mesh.visible = true;
  }
  put(i, p, s = 0) {
    const o = this.items[i];
    o.p.copy(p);
    o.s = s;
    o.go = false;
    this.dirty = true;
  }
  color(i, name) {
    this.tone.set(TONE[name], i * 4);
    this.mesh.geometry.attributes.aTone.needsUpdate = true;
  }
  pulse(i) {
    this.items[i].pulse = 1;
  }

  /** Стена листов перед камерой: cols × rows, занимает прямоугольник экрана. */
  wall({ x0 = -0.16, x1 = 0.94, y0 = -0.42, y1 = 0.86, d = 62, cols = 10 } = {}) {
    const at = this.view();
    const rows = Math.ceil(this.n / cols);
    const cw = (x1 - x0) / cols;
    const ch = (y1 - y0) / rows;
    const th = Math.tan((this.stage.camera.fov * Math.PI) / 360);
    const s = Math.min(cw * th * (16 / 9) * d, (ch * th * d) / RATIO) * 0.86;
    return Array.from({ length: this.n }, (_, n) => {
      const i = this.seat[n];
      const r = Math.floor(i / cols);
      const inRow = r === rows - 1 ? this.n - r * cols : cols;
      const k = (i % cols) + (cols - inRow) / 2;
      const x = x0 + cw * (k + 0.5);
      return { p: at(x, y1 - ch * (r + 0.5), d + 9 * ((k + 0.5) / cols - 0.5) ** 2), s };
    });
  }

  hide() {
    for (const o of this.items) {
      o.s = 0;
      o.go = false;
    }
    this.mesh.visible = false;
    this.dirty = true;
  }

  frame(t) {
    if (!this.mesh.visible) return;
    const m = this.m || (this.m = new THREE.Matrix4());
    const q = this.q || (this.q = new THREE.Quaternion());
    const e = this.e || (this.e = new THREE.Euler());
    const cam = this.stage.camera.quaternion;
    const sc = V();
    let any = false;
    for (const o of this.items) {
      let fl = 0;
      if (o.go) {
        const x = (t - o.t0) / o.dur;
        if (x >= 1) {
          o.p.copy(o.to);
          o.s = o.s1;
          o.go = false;
          if (o.done) {
            o.done();
            o.done = null;
          }
        } else if (x > 0) {
          const k = ease.inOut(x);
          const a = 1 - k;
          o.p
            .set(0, 0, 0)
            .addScaledVector(o.from, a * a)
            .addScaledVector(o.mid, 2 * a * k)
            .addScaledVector(o.to, k * k);
          o.s = o.s0 + (o.s1 - o.s0) * k;
          fl = Math.sin(x * Math.PI);
        }
      }
      o.pulse *= 0.9;
      const tilt = o.tilt * (1 + 6 * fl);
      e.set(fl * (o.rnd - 0.3) * 2.2, fl * (o.rnd * 5 - 2), tilt + Math.sin(t * 0.9 + o.i) * 0.012);
      q.setFromEuler(e).premultiply(cam);
      const s = o.s * (1 + 0.22 * o.pulse);
      m.compose(o.p, q, sc.set(s, s, s));
      this.mesh.setMatrixAt(o.i, m);
      this.cell[o.i * 3 + 2] = fl;
      any = any || o.s > 0.01 || o.go;
    }
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.geometry.attributes.aCell.needsUpdate = true;
    if (!any) this.mesh.visible = false;
  }
}
