// Сцена: свет и небо по времени суток, тени, мягкое затенение углов, свечение, камера, подстройка под слабый ноутбук.
import * as THREE from 'three';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';
import { NOISE } from './kit.js';

// az, el: где солнце (радианы); night: горят ли окна и прожекторы
export const HOURS = {
  night: {
    az: 1.05,
    el: -0.06,
    sunC: '#ff8a55',
    sunI: 0.35,
    skyC: '#6f8ad0',
    soilC: '#3a3644',
    hemi: 0.8,
    top: '#0b1a40',
    mid: '#26407c',
    hor: '#c98a72',
    fogC: '#454a72',
    fogS: '#b98272',
    fogK: 0.0019,
    night: 1.0,
    bloom: 0.5,
    expo: 1.05,
    cloud: 0.6,
  },
  dawn: {
    az: 0.98,
    el: 0.23,
    sunC: '#ffbd7a',
    sunI: 5.6,
    skyC: '#a9c6ea',
    soilC: '#a98a6c',
    hemi: 1.12,
    top: '#4f86ba',
    mid: '#a9cbe2',
    hor: '#ffdcae',
    fogC: '#d9d3cf',
    fogS: '#ffd097',
    fogK: 0.0025,
    night: 0.0,
    bloom: 0.24,
    expo: 0.98,
    cloud: 0.6,
  },
  noon: {
    az: 0.16,
    el: 0.86,
    sunC: '#fff0d6',
    sunI: 4.7,
    skyC: '#bcd6f2',
    soilC: '#b79f82',
    hemi: 1.22,
    top: '#2f78bd',
    mid: '#8fbfe2',
    hor: '#dcebf2',
    fogC: '#cfe0ea',
    fogS: '#eef0e8',
    fogK: 0.0015,
    night: 0.0,
    bloom: 0.12,
    expo: 0.97,
    cloud: 0.85,
  },
  dusk: {
    az: -0.92,
    el: 0.075,
    sunC: '#ff9a62',
    sunI: 1.7,
    skyC: '#8ea6e0',
    soilC: '#5a4a52',
    hemi: 1.02,
    top: '#142a5c',
    mid: '#4a5f9c',
    hor: '#ffb07a',
    fogC: '#6f6d92',
    fogS: '#f2a27c',
    fogK: 0.0017,
    night: 1.0,
    bloom: 0.5,
    expo: 1.12,
    cloud: 0.62,
  },
  gold: {
    az: 0.7,
    el: 0.36,
    sunC: '#ffd49a',
    sunI: 5.2,
    skyC: '#bcd6f2',
    soilC: '#a3a070',
    hemi: 1.22,
    top: '#3f88c8',
    mid: '#9ccbe6',
    hor: '#ffeecb',
    fogC: '#dfe3dd',
    fogS: '#ffe2b0',
    fogK: 0.0016,
    night: 0.1,
    bloom: 0.26,
    expo: 1.0,
    cloud: 0.75,
  },
};
const NUM = ['az', 'el', 'sunI', 'hemi', 'fogK', 'night', 'bloom', 'expo', 'cloud'];
const COL = ['sunC', 'skyC', 'soilC', 'top', 'mid', 'hor', 'fogC', 'fogS'];

export const ease = {
  out: (t) => 1 - (1 - t) ** 3,
  inOut: (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2),
  land: (t) => {
    const c = 1.2;
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2;
  },
  lin: (t) => t,
};

const VERT = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const AO = /* glsl */ `
  varying vec2 vUv; uniform sampler2D tDepth; uniform mat4 uPI; uniform float uR, uK, uA;
  float hh(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
  vec3 vp(vec2 uv){ float z = texture2D(tDepth, uv).x; vec4 p = uPI * vec4(vec3(uv, z) * 2.0 - 1.0, 1.0); return p.xyz / p.w; }
  void main(){ vec3 P = vp(vUv); if (-P.z > 520.0) { gl_FragColor = vec4(1.0); return; }
    vec2 px = 1.0 / vec2(textureSize(tDepth, 0)); vec3 r = vp(vUv + vec2(px.x, 0.0)) - P, l = P - vp(vUv - vec2(px.x, 0.0)), u = vp(vUv + vec2(0.0, px.y)) - P, d = P - vp(vUv - vec2(0.0, px.y));
    vec3 N = normalize(cross(abs(r.z) < abs(l.z) ? r : l, abs(u.z) < abs(d.z) ? u : d)); float s = 0.0;
    for (int k = 0; k < 2; k++) { float R = k == 0 ? uR : uR * 4.5; float rad = min(R * uK / -P.z, 0.22); float ph = hh(gl_FragCoord.xy + float(k) * 37.0) * 6.2832; float a = 0.0;
      for (int i = 0; i < 9; i++) { float t = (float(i) + 0.6) / 9.0; float an = ph + float(i) * 2.399; vec3 v = vp(vUv + vec2(cos(an) / uA, sin(an)) * rad * t) - P; float d2 = dot(v, v); a += max(dot(v, N) - 0.002 * -P.z, 0.0) / (d2 + 0.02 * R * R) * R * max(0.0, 1.0 - d2 / (R * R * 1.6)); }
      s += a / 9.0 * (k == 0 ? 1.15 : 1.25); }
    gl_FragColor = vec4(vec3(clamp(1.0 - s, 0.0, 1.0)), 1.0); }`;
const BLUR = /* glsl */ `
  varying vec2 vUv; uniform sampler2D tAO, tDepth; uniform vec2 uD; uniform float uNear, uFar;
  float lz(vec2 uv){ float z = texture2D(tDepth, uv).x; return uNear * uFar / (uFar - z * (uFar - uNear)); }
  void main(){ float c = lz(vUv), s = 0.0, w = 0.0; for (int i = -3; i <= 3; i++) { vec2 o = uD * float(i); float k = exp(-float(i * i) / 7.0) * step(abs(lz(vUv + o) - c), 0.02 * c + 0.25); s += texture2D(tAO, vUv + o).r * k; w += k; } gl_FragColor = vec4(vec3(s / max(w, 1e-4)), 1.0); }`;
const MIX =
  'varying vec2 vUv; uniform sampler2D tC, tAO; uniform float uAO; void main(){ vec4 c = texture2D(tC, vUv); float a = mix(1.0, texture2D(tAO, vUv).r, uAO); c.rgb *= mix(vec3(a), pow(vec3(a), vec3(0.86, 0.96, 1.05)), 0.7); gl_FragColor = c; }';
const OUT = /* glsl */ `
  varying vec2 vUv; uniform sampler2D tC; uniform float uExpo, uVeil, uSide, uT; uniform vec3 uVeilC; uniform vec2 uReach;
  float hh(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  vec3 tone(vec3 c){ float x = min(c.r, min(c.g, c.b)); float o = x < 0.08 ? x - 6.25 * x * x : 0.04; c -= o; float p = max(c.r, max(c.g, c.b)); const float st = 0.76; if (p < st) return c; float d = 1.0 - st; float np = 1.0 - d * d / (p + d - st); c *= np / p; float g = 1.0 - 1.0 / (0.15 * (p - np) + 1.0); return mix(c, vec3(np), g); }
  vec3 srgb(vec3 c){ return mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
  void main(){ vec3 c = texture2D(tC, vUv).rgb * uExpo; vec2 q = vUv - 0.5; c *= 1.0 - 0.32 * smoothstep(0.25, 0.95, length(q * vec2(1.1, 1.0))); c = srgb(tone(c)); c = mix(c, c * c * (3.0 - 2.0 * c), 0.34); c = max(mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, 1.13), 0.0);
    float v = uSide < 0.5 ? 1.0 - smoothstep(uReach.x, uReach.y, vUv.x) : uSide < 1.5 ? smoothstep(0.42, 0.80, vUv.x) : 1.0 - smoothstep(0.10, 0.62, vUv.y); c = mix(c, uVeilC, uVeil * v); c += (hh(gl_FragCoord.xy + uT) - 0.5) / 190.0; gl_FragColor = vec4(c, 1.0); }`;

/** Ступени качества: чёткость, затенение углов, свечение, сглаживание, живые тени. */
const LEVELS = [
  [2, 1, 1, 4, 1],
  [1.25, 1, 1, 4, 1],
  [1, 1, 1, 2, 1],
  [0.85, 0, 1, 2, 1],
  [0.7, 0, 0, 0, 0],
  [0.5, 0, 0, 0, 0],
];

export class Stage {
  constructor(canvas, { quality = 'auto' } = {}) {
    this.canvas = canvas;
    this.quality = quality;
    this.t = 0;
    this.last = 0;
    this.tweens = [];
    this.onFrame = new Set();
    this.movers = [];
    this.lvl = 0;
    const r = (this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: false,
      powerPreference: 'high-performance',
      alpha: false,
    }));
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.NoToneMapping;
    r.outputColorSpace = THREE.LinearSRGBColorSpace;
    r.autoClear = true;
    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2('#ffffff', 0.001);
    this.camera = new THREE.PerspectiveCamera(30, 16 / 9, 1.5, 2600);
    this.cam = { az: 0.55, pol: 1.38, r: 170, tx: 0, ty: 12, tz: 0, sx: 0, sy: 0 };
    this.camT = { ...this.cam };
    this.camK = 1.6;
    this.spin = 1;
    const c = (v) => ({ value: new THREE.Color(v) });
    this.U = {
      uTime: { value: 0 },
      uNight: { value: 0 },
      uFogC: c('#fff'),
      uFogS: c('#fff'),
      uFogK: { value: 0.003 },
      uSunDir: { value: new THREE.Vector3(0, 1, 0) },
      uDone: { value: 0 },
    };
    this.lights();
    this.skyDome();
    this.pipeline();
    this.hour = { ...HOURS.dawn };
    this.hourName = 'dawn';
    this.applyHour(HOURS.dawn);
    this.dprMax = Math.min(window.devicePixelRatio || 1, 2);
    this.dpr = this.dprMax;
    this.resize();
    window.addEventListener('resize', () => this.resize());
    this.pointer();
    this.loop = this.loop.bind(this);
    this.running = true;
    requestAnimationFrame(this.loop);
  }

  lights() {
    this.hemi = new THREE.HemisphereLight('#fff', '#888', 1.6);
    const s = (this.sun = new THREE.DirectionalLight('#fff', 3));
    s.castShadow = true;
    s.shadow.mapSize.set(4096, 4096);
    s.shadow.bias = -0.0004;
    s.shadow.normalBias = 0.14;
    s.shadow.radius = 3.2;
    const c = s.shadow.camera;
    c.left = -130;
    c.right = 130;
    c.top = 95;
    c.bottom = -95;
    c.near = 20;
    c.far = 620;
    this.scene.add(this.hemi, s, s.target);
    s.target.position.set(4, 0, 4);
  }
  /** Куда светят тени: вокруг школы или шире, если в кадре обе стройки. */
  shadowBox(w = 130, h = 95, x = 4, z = 4) {
    const c = this.sun.shadow.camera;
    c.left = -w;
    c.right = w;
    c.top = h;
    c.bottom = -h;
    c.updateProjectionMatrix();
    this.sun.target.position.set(x, 0, z);
    this.placeSun();
  }
  placeSun() {
    const d = this.U.uSunDir.value;
    this.sun.position.copy(this.sun.target.position).addScaledVector(d, 300);
    this.sun.target.updateMatrixWorld();
  }

  skyDome() {
    this.skyU = {
      uTop: { value: new THREE.Color() },
      uMid: { value: new THREE.Color() },
      uHor: { value: new THREE.Color() },
      uSunC: { value: new THREE.Color() },
      uSunDir: this.U.uSunDir,
      uInv: { value: new THREE.Matrix4() },
      uCam: { value: new THREE.Vector3() },
      uTime: this.U.uTime,
      uNight: this.U.uNight,
      uCloud: { value: 0.5 },
      uFogC: this.U.uFogC,
      uFogS: this.U.uFogS,
    };
    const m = new THREE.ShaderMaterial({
      uniforms: this.skyU,
      depthTest: false,
      depthWrite: false,
      fog: false,
      vertexShader: 'varying vec2 vP; void main(){ vP = position.xy; gl_Position = vec4(position.xy, 1.0, 1.0); }',
      fragmentShader: `varying vec2 vP; uniform vec3 uTop, uMid, uHor, uSunC, uSunDir, uCam, uFogC, uFogS; uniform mat4 uInv; uniform float uTime, uNight, uCloud; ${NOISE}
        void main(){ vec4 q = uInv * vec4(vP, 1.0, 1.0); vec3 d = normalize(q.xyz / q.w - uCam); float y = max(d.y, 0.0); float s = max(dot(d, uSunDir), 0.0); float side = 0.5 + 0.5 * dot(normalize(d.xz + 1e-5), normalize(uSunDir.xz + 1e-5)); vec3 edge = mix(uFogC, uFogS, pow(max(dot(normalize(vec3(d.x, 0.0, d.z)), uSunDir), 0.0), 5.0)); vec3 hor = mix(mix(uFogC, uMid, 0.35), uHor, smoothstep(0.15, 0.85, side)); vec3 c = mix(edge, hor, smoothstep(0.0, 0.055, y)); c = mix(c, uMid, smoothstep(0.03, 0.24, y)); c = mix(c, uTop, smoothstep(0.12, 0.62, y));
          c = mix(c, uSunC, 0.34 * pow(s, 10.0) + 0.16 * pow(s, 2.5) * (1.0 - smoothstep(0.0, 0.35, y))); c += uSunC * (smoothstep(0.99955, 0.9998, s) * 5.0 + pow(s, 420.0) * 0.8);
          if (d.y > 0.01) { vec2 p = d.xz / (d.y + 0.10) * 1.15 + uTime * 0.0045; float n = fbm(p + fbm(p * 1.7) * 0.7); float k = smoothstep(0.50, 0.86, n) * uCloud * smoothstep(0.01, 0.16, d.y); vec3 cc = mix(mix(hor, vec3(1.0), 0.45), uSunC, 0.35 * pow(s, 3.0)); c = mix(c, mix(cc, uMid * 0.8 + uSunC * 0.22, uNight), k * 0.8); }
          c += uNight * step(0.9984, h21(floor(d.xz / (d.y + 0.35) * 260.0))) * smoothstep(0.18, 0.55, d.y) * 0.5; gl_FragColor = vec4(c, 1.0); }`,
    });
    const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m);
    q.frustumCulled = false;
    q.renderOrder = -100;
    this.scene.add(q);
  }

  pipeline() {
    const f = (fragmentShader, uniforms) =>
      new FullScreenQuad(
        new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader, uniforms, depthTest: false, depthWrite: false }),
      );
    const v = (value) => ({ value });
    const half = { type: THREE.HalfFloatType };
    this.rt = new THREE.WebGLRenderTarget(4, 4, {
      ...half,
      samples: 4,
      depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType),
    });
    this.rc = new THREE.WebGLRenderTarget(4, 4, { ...half, depthBuffer: false });
    this.ra = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false });
    this.rb = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false });
    const d = v(this.rt.depthTexture);
    this.qAO = f(AO, { tDepth: d, uPI: v(new THREE.Matrix4()), uR: v(1.15), uK: v(1), uA: v(1.78) });
    this.qBlur = f(BLUR, { tAO: v(null), tDepth: d, uD: v(new THREE.Vector2()), uNear: v(1.5), uFar: v(2600) });
    this.qMix = f(MIX, { tC: v(this.rt.texture), tAO: v(this.ra.texture), uAO: v(1) });
    this.bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.3, 0.55, 0.92);
    this.qOut = f(OUT, {
      tC: v(this.rc.texture),
      uExpo: v(1),
      uVeil: v(0),
      uSide: v(0),
      uT: v(0),
      uVeilC: v(new THREE.Vector3(1, 1, 1)),
      uReach: v(new THREE.Vector2(0.2, 0.6)),
    });
    this.reach = [0.2, 0.6];
    this.veilT = 0;
    this.useAO = true;
    this.useBloom = true;
  }
  /** Подложка под текстом: side 0 слева, 1 справа, 2 снизу. */
  veil(a, { dark = false, side = 0, reach = [0.2, 0.6] } = {}) {
    this.veilT = a;
    this.reach = reach;
    const u = this.qOut.material.uniforms;
    if (a > 0) {
      this.veilC = dark ? [0.043, 0.075, 0.15] : [0.965, 0.955, 0.935];
      if (u.uSide.value !== side) {
        u.uSide.value = side;
        u.uVeil.value = 0;
      }
    }
  }

  // ---------- время суток ----------
  setHour(name, dur = 2.6) {
    if (name === this.hourName) return;
    const a = { ...this.hour };
    const b = HOURS[name];
    this.hourName = name;
    if (this.hourTween) this.hourTween.cancel();
    if (!dur) {
      this.applyHour(b);
      return;
    }
    this.hourTween = this.tween(
      dur,
      (e) => {
        const h = {};
        for (const k of NUM) h[k] = a[k] + (b[k] - a[k]) * e;
        for (const k of COL) h[k] = `#${new THREE.Color(a[k]).lerp(new THREE.Color(b[k]), e).getHexString()}`;
        this.applyHour(h);
      },
      ease.inOut,
      0,
      () => {
        this.hourTween = null;
      },
    );
  }
  applyHour(h) {
    this.hour = { ...h };
    const d = this.U.uSunDir.value;
    d.set(Math.sin(h.az) * Math.cos(h.el), Math.sin(h.el), Math.cos(h.az) * Math.cos(h.el)).normalize();
    this.placeSun();
    this.sun.color.set(h.sunC);
    this.sun.intensity = h.sunI;
    this.hemi.color.set(h.skyC);
    this.hemi.groundColor.set(h.soilC);
    this.hemi.intensity = h.hemi;
    const s = this.skyU;
    s.uTop.value.set(h.top);
    s.uMid.value.set(h.mid);
    s.uHor.value.set(h.hor);
    s.uSunC.value.set(h.sunC);
    s.uCloud.value = h.cloud;
    this.U.uFogC.value.set(h.fogC);
    this.U.uFogS.value.set(h.fogS);
    this.U.uFogK.value = h.fogK;
    this.U.uNight.value = h.night;
    this.bloom.strength = h.bloom;
    this.qOut.material.uniforms.uExpo.value = h.expo;
    this.shadowDirty = true;
  }

  // ---------- камера ----------
  look(v, { k = 1.6, instant = false } = {}) {
    const t = { ...this.camT, sx: 0, sy: 0, ...v };
    t.az += Math.round((this.cam.az - t.az) / (2 * Math.PI)) * 2 * Math.PI;
    this.camT = t;
    this.camK = k;
    if (instant) this.cam = { ...t };
  }
  project(x, y, z) {
    const v = new THREE.Vector3(x, y, z).project(this.camera);
    return {
      x: (v.x * 0.5 + 0.5) * this.W,
      y: (-v.y * 0.5 + 0.5) * this.H,
      on: v.z < 1 && Math.abs(v.x) < 1.2 && Math.abs(v.y) < 1.2,
    };
  }
  pointer() {
    const c = this.canvas;
    let d = null;
    c.addEventListener('pointerdown', (e) => {
      d = { x: e.clientX, y: e.clientY, az: this.camT.az, pol: this.camT.pol };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener('pointermove', (e) => {
      if (!d) return;
      this.camT.az = d.az - (e.clientX - d.x) * 0.005;
      this.camT.pol = Math.min(1.53, Math.max(0.35, d.pol - (e.clientY - d.y) * 0.0032));
      this.camK = 8;
    });
    for (const n of ['pointerup', 'pointercancel'])
      c.addEventListener(n, () => {
        d = null;
      });
    c.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        this.camT.r = Math.min(420, Math.max(18, this.camT.r * Math.exp(e.deltaY * 0.001)));
        this.camK = 6;
      },
      { passive: false },
    );
  }

  // ---------- цикл ----------
  tween(dur, fn, ez = ease.out, delay = 0, done = null) {
    const w = {
      t0: this.t + delay,
      dur,
      fn,
      ez,
      done,
      dead: false,
      cancel() {
        this.dead = true;
      },
    };
    this.tweens.push(w);
    if (delay <= 0) fn(ez(0));
    return w;
  }
  resize() {
    const p = this.canvas.parentElement;
    this.W = p.clientWidth || innerWidth;
    this.H = p.clientHeight || innerHeight;
    const w = Math.max(2, Math.round(this.W * this.dpr));
    const h = Math.max(2, Math.round(this.H * this.dpr));
    this.renderer.setPixelRatio(1);
    this.renderer.setSize(w, h, false);
    this.rt.setSize(w, h);
    this.rc.setSize(w, h);
    const a = this.dpr > 1.1 ? 0.5 : 0.75;
    this.ra.setSize(Math.round(w * a), Math.round(h * a));
    this.rb.setSize(this.ra.width, this.ra.height);
    this.bloom.setSize(w, h);
    this.camera.aspect = this.W / this.H;
  }
  step(dt) {
    this.t += dt;
    this.U.uTime.value = this.t;
    const list = this.tweens;
    this.tweens = [];
    for (const w of list) {
      if (w.dead) continue;
      const x = (this.t - w.t0) / w.dur;
      if (x < 0) {
        this.tweens.push(w);
        continue;
      }
      if (x >= 1) {
        w.dead = true;
        w.fn(w.ez(1));
        if (w.done) w.done();
      } else {
        w.fn(w.ez(x));
        this.tweens.push(w);
      }
      this.shadowDirty = true;
    }
    for (const m of this.movers) m(this.t, dt);
    const c = this.cam;
    const g = this.camT;
    const f = 1 - Math.exp(-dt * this.camK);
    for (const k in c) c[k] += (g[k] - c[k]) * f;
    if (this.spin && !this.still) g.az += dt * 0.012 * this.spin;
    const u = this.qOut.material.uniforms;
    u.uVeil.value += (this.veilT - u.uVeil.value) * (1 - Math.exp(-dt * 3));
    if (this.veilC) {
      const vc = u.uVeilC.value;
      const k = u.uVeil.value < 0.05 ? 1 : 1 - Math.exp(-dt * 3);
      vc.x += (this.veilC[0] - vc.x) * k;
      vc.y += (this.veilC[1] - vc.y) * k;
      vc.z += (this.veilC[2] - vc.z) * k;
    }
    {
      const q = u.uReach.value;
      const k = 1 - Math.exp(-dt * 3);
      q.x += (this.reach[0] - q.x) * k;
      q.y += (this.reach[1] - q.y) * k;
    }
    u.uT.value = (this.t * 60) % 97;
    const r = c.r * Math.max(1, (16 / 9 / this.camera.aspect) * 0.96);
    const sp = Math.sin(c.pol);
    const cm = this.camera;
    cm.position.set(
      c.tx + r * sp * Math.sin(c.az),
      Math.max(1.7, c.ty + r * Math.cos(c.pol)),
      c.tz + r * sp * Math.cos(c.az),
    );
    cm.lookAt(c.tx, c.ty, c.tz);
    cm.setViewOffset(this.W, this.H, -c.sx * this.W, c.sy * this.H, this.W, this.H);
    cm.updateMatrixWorld();
    const s = this.skyU;
    s.uInv.value.copy(cm.matrixWorld).multiply(cm.projectionMatrixInverse);
    s.uCam.value.copy(cm.position);
    for (const fn of this.onFrame) fn(this.t, dt);
  }
  render() {
    const r = this.renderer;
    r.setRenderTarget(this.rt);
    r.render(this.scene, this.camera);
    const mu = this.qMix.material.uniforms;
    if (this.useAO) {
      const a = this.qAO.material.uniforms;
      a.uPI.value.copy(this.camera.projectionMatrixInverse);
      a.uK.value = 0.5 / Math.tan((this.camera.fov * Math.PI) / 360);
      a.uA.value = this.camera.aspect;
      r.setRenderTarget(this.ra);
      this.qAO.render(r);
      const b = this.qBlur.material.uniforms;
      b.tAO.value = this.ra.texture;
      b.uD.value.set(1 / this.ra.width, 0);
      r.setRenderTarget(this.rb);
      this.qBlur.render(r);
      b.tAO.value = this.rb.texture;
      b.uD.value.set(0, 1 / this.ra.height);
      r.setRenderTarget(this.ra);
      this.qBlur.render(r);
    }
    mu.uAO.value = this.useAO ? 1 : 0;
    r.setRenderTarget(this.rc);
    this.qMix.render(r);
    if (this.useBloom && this.bloom.strength > 0.02) this.bloom.render(r, null, this.rc, 0, false);
    r.setRenderTarget(null);
    this.qOut.render(r);
  }
  loop(now) {
    if (!this.running) return;
    requestAnimationFrame(this.loop);
    const raw = now - this.last;
    const dt = Math.min(raw / 1000, 0.05);
    this.last = now;
    if (this.paused) return;
    this.step(dt);
    this.render();
    this.adapt(raw);
  }
  /** Раз в секунду смотрим на среднее время кадра и снижаем нагрузку по ступеням. */
  adapt(ms) {
    if (this.quality !== 'auto' || document.hidden || ms > 1500 || this.t < 1.2) return;
    this.acc = (this.acc || 0) + ms;
    this.cnt = (this.cnt || 0) + 1;
    if (this.acc < 900 || this.cnt < 3) return;
    const avg = this.acc / this.cnt;
    this.acc = 0;
    this.cnt = 0;
    if (avg < 25) {
      this.hot = 0;
      return;
    }
    this.hot = (this.hot || 0) + 1;
    if (this.hot < 2 && avg < 55) return;
    this.hot = 0;
    this.level(this.lvl + (avg > 120 ? 4 : avg > 55 ? 2 : 1));
  }
  level(n) {
    n = Math.min(n, LEVELS.length - 1);
    if (n <= this.lvl) return;
    this.lvl = n;
    const [dpr, ao, bloom, msaa, live] = LEVELS[n];
    this.dpr = Math.min(this.dprMax, dpr);
    this.useAO = !!ao;
    this.useBloom = !!bloom;
    if (this.rt.samples !== msaa) {
      this.rt.samples = msaa;
      this.rt.dispose();
    }
    if (n > 2) {
      const s = this.sun.shadow;
      if (s.mapSize.x > 2048) {
        s.mapSize.set(2048, 2048);
        s.map?.dispose();
        s.map = null;
      }
    }
    this.renderer.shadowMap.autoUpdate = !!live;
    this.resize();
  }
  settle(sec = 6) {
    for (let i = 0; i < sec * 30; i += 1) this.step(1 / 30);
    this.render();
  }
}
