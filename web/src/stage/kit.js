// Кирпичики сцены: наборы одинаковых деталей, материалы с рисунком, сборка сложных форм из простых.
import * as THREE from 'three';

export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// --- туман считаем сами: у земли гуще, в сторону солнца теплее
THREE.ShaderChunk.fog_pars_vertex = 'varying vec3 vFogW; varying float vFogD;';
THREE.ShaderChunk.fog_vertex = 'vFogD = -mvPosition.z; vFogW = (inverse(viewMatrix) * mvPosition).xyz;';
THREE.ShaderChunk.fog_pars_fragment = /* glsl */ `
  uniform vec3 uFogC, uFogS, uSunDir; uniform float uFogK; varying vec3 vFogW; varying float vFogD;`;
THREE.ShaderChunk.fog_fragment = /* glsl */ `
  { vec3 fd = normalize(vFogW - cameraPosition); float low = mix(1.0, 0.35, smoothstep(4.0, 90.0, vFogW.y));
    float fa = 1.0 - exp(-pow(vFogD * uFogK * low, 1.35)); vec3 fc = mix(uFogC, uFogS, pow(max(dot(fd, uSunDir), 0.0), 5.0));
    gl_FragColor.rgb = mix(gl_FragColor.rgb, fc, fa); }`;

const NOISE = /* glsl */ `
  float h21(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
  float fbm(vec2 p){ float a = 0.0, k = 0.5; for (int i = 0; i < 4; i++) { a += k * vn(p); p = p * 2.03 + 17.1; k *= 0.5; } return a; }
  vec2 wallUV(vec3 p, vec3 n){ return abs(n.y) > 0.6 ? p.xz : abs(n.x) > abs(n.z) ? p.zy : p.xy; }`;

// рисунок поверхности: k = насколько он виден, id = оттенок отдельного блока
const PATTERN = {
  plain: '',
  block: /* glsl */ `{ vec2 q = wallUV(vWp, vWn) / vec2(0.62, 0.25); q.x += 0.5 * mod(floor(q.y), 2.0); vec2 c = floor(q), f = fract(q), w = fwidth(q) * 0.9 + 0.028;
      vec2 j = smoothstep(vec2(0.0), w, f) * smoothstep(vec2(0.0), w, 1.0 - f); float fade = clamp(1.25 - max(w.x, w.y) * 1.5, 0.0, 1.0) * vA.w;
      diffuseColor.rgb *= mix(1.0, (0.60 + 0.40 * j.x * j.y) * (0.90 + 0.17 * h21(c)), fade); diffuseColor.rgb *= 1.0 - 0.07 * vn(vWp.xz * 0.4 + vWp.y); }`,
  concrete: /* glsl */ `{ vec2 q = wallUV(vWp, vWn); float n = fbm(q * 0.7) * 0.22 + vn(q * 7.0) * 0.06; diffuseColor.rgb *= 0.90 + n;
      vec2 g = abs(fract(q / vec2(3.0, 1.5)) - 0.5) / fwidth(q / vec2(3.0, 1.5)); float l = 1.0 - min(min(g.x, g.y), 1.0); if (abs(vWn.y) < 0.5) diffuseColor.rgb *= 1.0 - 0.0 * l; }`,
  sheet: /* glsl */ `{ vec2 q = wallUV(vWp, vWn); float r = abs(fract(q.x / 0.26) - 0.5) * 2.0; float w = fwidth(q.x / 0.26); diffuseColor.rgb *= mix(0.92, 0.82 + 0.24 * smoothstep(0.2, 0.8, r), clamp(1.4 - w * 2.0, 0.0, 1.0)); }`,
  windows: /* glsl */ `{ vec2 q = wallUV(vWp, vWn); if (abs(vWn.y) < 0.5) { vec2 g = q / vec2(3.4, 3.2); vec2 c = floor(g), f = fract(g); vec2 w = fwidth(g); float fade = clamp(1.3 - max(w.x, w.y) * 1.4, 0.0, 1.0);
      float win = smoothstep(0.22, 0.22 + w.x, f.x) * smoothstep(0.22, 0.22 + w.x, 1.0 - f.x) * smoothstep(0.28, 0.28 + w.y, f.y) * smoothstep(0.16, 0.16 + w.y, 1.0 - f.y);
      diffuseColor.rgb *= mix(0.80, 1.0 - 0.52 * win, fade); float lit = step(1.0 - 0.42 * uNight, h21(c + vB.a * 91.0)); litGlow = vec3(1.0, 0.62, 0.28) * mix(0.10, win, fade) * lit * uNight * 0.85; } }`,
};

const GLOW = /* glsl */ `
  vec3 hue(float k){ return k < 0.5 ? vec3(1.0, 0.56, 0.02) : k < 1.5 ? vec3(1.0, 0.075, 0.02) : k < 2.5 ? vec3(0.06, 0.62, 0.30) : vec3(1.0, 0.80, 0.55); }`;

/** Материал набора деталей. Свойства детали: aA = верх обрезки, сила свечения, цвет свечения, сила рисунка; aB = цвет и случайное число. */
export function instMat(
  U,
  { pattern = 'plain', opacity = 1, emissive = 0, side = THREE.FrontSide, edge = true, lit = false } = {},
) {
  const m = new THREE.MeshLambertMaterial({ color: '#ffffff', transparent: opacity < 1, opacity, side });
  const patch = (sh, depth) => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader =
      `attribute vec4 aA; attribute vec4 aB; varying vec4 vA, vB; varying vec3 vWp, vWn;\n${sh.vertexShader}`.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vA = aA; vB = aB; vWp = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;
        { mat3 im = mat3(instanceMatrix); vWn = normalize(mat3(modelMatrix) * (im * (normal / vec3(dot(im[0], im[0]), dot(im[1], im[1]), dot(im[2], im[2]))))); }`,
      );
    sh.fragmentShader = `varying vec4 vA, vB; varying vec3 vWp, vWn; uniform float uTime, uNight;\n${depth ? '' : NOISE + GLOW}\n${sh.fragmentShader}`;
    if (depth)
      sh.fragmentShader = sh.fragmentShader.replace(
        '#include <clipping_planes_fragment>',
        'if (vWp.y > vA.x) discard;\n#include <clipping_planes_fragment>',
      );
    else {
      sh.fragmentShader = sh.fragmentShader
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
          if (vWp.y > vA.x) discard; vec3 litGlow = vec3(0.0); diffuseColor.rgb *= vB.rgb; ${PATTERN[pattern]}
          float gk = vA.y; vec3 gc = hue(vA.z); ${edge ? 'float cut = vA.x < 900.0 ? smoothstep(0.55, 0.0, vA.x - vWp.y) : 0.0;' : 'float cut = 0.0;'}
          diffuseColor.rgb = mix(diffuseColor.rgb, gc, clamp(gk * 0.55, 0.0, 0.9));`,
        )
        .replace(
          '#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>
          totalEmissiveRadiance += gc * gk * 0.34 + hue(0.0) * cut * 1.5 + litGlow ${emissive ? `+ vB.rgb * ${emissive.toFixed(2)}` : ''} ${lit ? '+ mix(vec3(1.0, 0.50, 0.16), vec3(1.0, 0.72, 0.38), vB.a) * vA.w * uNight * (0.75 + 0.6 * vB.a)' : ''};`,
        );
    }
  };
  m.onBeforeCompile = (sh) => patch(sh, false);
  m.customProgramCacheKey = () => `inst-${pattern}-${emissive}-${edge}-${lit}`;
  const d = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide });
  d.onBeforeCompile = (sh) => patch(sh, true);
  d.customProgramCacheKey = () => 'inst-depth';
  m.userData.depth = d;
  m.fog = true;
  return m;
}

/** Материал собранной формы: цвет в вершинах. */
export function solidMat(U, { pattern = 'plain', opacity = 1, emissive = 0, side = THREE.FrontSide } = {}) {
  const m = new THREE.MeshLambertMaterial({ vertexColors: true, transparent: opacity < 1, opacity, side });
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, { uGlowK: m.userData.glow, uHue: m.userData.hue });
    sh.vertexShader = `varying vec3 vWp, vWn;\n${sh.vertexShader}`.replace(
      '#include <begin_vertex>',
      '#include <begin_vertex>\n vWp = (modelMatrix * vec4(transformed, 1.0)).xyz; vWn = normalize(mat3(modelMatrix) * normal);',
    );
    sh.fragmentShader =
      `varying vec3 vWp, vWn; uniform float uTime, uNight, uGlowK, uHue;\n${NOISE}${GLOW}\n${sh.fragmentShader}`
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>\n vec4 vA = vec4(999.0, 0.0, 0.0, 1.0); vec4 vB = vec4(1.0); vec3 litGlow = vec3(0.0); ${PATTERN[pattern]} diffuseColor.rgb = mix(diffuseColor.rgb, hue(uHue), uGlowK * 0.6);`,
        )
        .replace(
          '#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>\n totalEmissiveRadiance += litGlow + hue(uHue) * uGlowK * 0.5 ${emissive ? `+ vColor.rgb * ${emissive.toFixed(2)}` : ''};`,
        );
  };
  m.userData.glow = { value: 0 };
  m.userData.hue = { value: 0 };
  m.customProgramCacheKey = () => `solid-${pattern}-${emissive}`;
  m.fog = true;
  return m;
}

const tmpM = new THREE.Matrix4();
const tmpQ = new THREE.Quaternion();
const tmpE = new THREE.Euler();
const tmpP = new THREE.Vector3();
const tmpS = new THREE.Vector3();
const tmpC = new THREE.Color();
/** Набор одинаковых деталей одним вызовом отрисовки. */
export class Kit {
  constructor(scene, geo, mat, cap, { cast = true, receive = true, order = 0 } = {}) {
    this.cap = cap;
    this.items = [];
    this.geo = geo.clone();
    this.mesh = new THREE.InstancedMesh(this.geo, mat, cap);
    const m = this.mesh;
    m.count = 0;
    m.frustumCulled = false;
    m.castShadow = cast;
    m.receiveShadow = receive;
    m.renderOrder = order;
    if (mat.userData.depth) m.customDepthMaterial = mat.userData.depth;
    this.a = new Float32Array(cap * 4);
    this.b = new Float32Array(cap * 4);
    this.geo.setAttribute('aA', new THREE.InstancedBufferAttribute(this.a, 4));
    this.geo.setAttribute('aB', new THREE.InstancedBufferAttribute(this.b, 4));
    this.r = rng(cap + 7);
    scene.add(m);
  }
  /** x, z: центр; y: низ детали. color: цвет, top: выше этой отметки деталь не видна. */
  add(o) {
    const i = this.items.length;
    if (i >= this.cap) throw new Error(`мало места в наборе деталей: ${this.cap}`);
    const it = {
      x: 0,
      y: 0,
      z: 0,
      rx: 0,
      ry: 0,
      rz: 0,
      sx: 1,
      sy: 1,
      sz: 1,
      color: '#ffffff',
      top: 999,
      glow: 0,
      hue: 0,
      pat: 1,
      on: 1,
      ...o,
    };
    this.items.push(it);
    tmpC.set(it.color);
    if (it.vary) {
      const v = 1 + (this.r() - 0.5) * it.vary;
      tmpC.multiplyScalar(v);
    }
    this.b.set([tmpC.r, tmpC.g, tmpC.b, this.r()], i * 4);
    this.a.set([it.top, it.glow, it.hue, it.pat], i * 4);
    this.put(i);
    this.mesh.count = i + 1;
    this.geo.attributes.aB.needsUpdate = true;
    this.geo.attributes.aA.needsUpdate = true;
    return i;
  }
  put(i) {
    const o = this.items[i];
    tmpE.set(o.rx, o.ry, o.rz, 'YXZ');
    tmpQ.setFromEuler(tmpE);
    tmpP.set(o.x, o.y + (o.mid ? 0 : o.sy / 2), o.z);
    tmpS.set(o.sx * o.on, o.sy * o.on, o.sz * o.on);
    this.mesh.setMatrixAt(i, tmpM.compose(tmpP, tmpQ, tmpS));
    this.mesh.instanceMatrix.needsUpdate = true;
  }
  top(i, v) {
    this.items[i].top = v;
    this.a[i * 4] = v;
    this.geo.attributes.aA.needsUpdate = true;
  }
  glow(i, k, hue) {
    this.a[i * 4 + 1] = k;
    if (hue !== undefined) this.a[i * 4 + 2] = hue;
    this.geo.attributes.aA.needsUpdate = true;
  }
  pat(i, v) {
    this.a[i * 4 + 3] = v;
    this.geo.attributes.aA.needsUpdate = true;
  }
  tint(i, color, k = 1) {
    tmpC.set(color);
    const j = i * 4;
    this.b[j] += (tmpC.r - this.b[j]) * k;
    this.b[j + 1] += (tmpC.g - this.b[j + 1]) * k;
    this.b[j + 2] += (tmpC.b - this.b[j + 2]) * k;
    this.geo.attributes.aB.needsUpdate = true;
  }
}

/** Сборка сложной формы из коробок, балок и цилиндров в одну сетку. */
export class Shape {
  constructor() {
    this.p = [];
    this.n = [];
    this.c = [];
    this.i = [];
  }
  geo(g, m, color) {
    g.applyMatrix4(m);
    const off = this.p.length / 3;
    tmpC.set(color);
    const P = g.attributes.position.array;
    const N = g.attributes.normal.array;
    for (let k = 0; k < P.length; k += 1) {
      this.p.push(P[k]);
      this.n.push(N[k]);
    }
    for (let k = 0; k < P.length / 3; k += 1) this.c.push(tmpC.r, tmpC.g, tmpC.b);
    const I = g.index ? g.index.array : [...Array(P.length / 3).keys()];
    for (const v of I) this.i.push(v + off);
    g.dispose();
    return this;
  }
  box(w, h, d, x, y, z, color, ry = 0, rx = 0, rz = 0) {
    return this.geo(
      new THREE.BoxGeometry(w, h, d),
      new THREE.Matrix4().compose(
        new THREE.Vector3(x, y, z),
        new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)),
        new THREE.Vector3(1, 1, 1),
      ),
      color,
    );
  }
  cyl(r, h, x, y, z, color, { axis = 'y', r2 = r, seg = 14 } = {}) {
    const e =
      axis === 'x'
        ? new THREE.Euler(0, 0, Math.PI / 2)
        : axis === 'z'
          ? new THREE.Euler(Math.PI / 2, 0, 0)
          : new THREE.Euler();
    return this.geo(
      new THREE.CylinderGeometry(r2, r, h, seg),
      new THREE.Matrix4().compose(
        new THREE.Vector3(x, y, z),
        new THREE.Quaternion().setFromEuler(e),
        new THREE.Vector3(1, 1, 1),
      ),
      color,
    );
  }
  beam(a, b, t, color) {
    const A = new THREE.Vector3(...a);
    const B = new THREE.Vector3(...b);
    const d = B.clone().sub(A);
    const l = d.length();
    const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
    return this.geo(
      new THREE.BoxGeometry(t, l, t),
      new THREE.Matrix4().compose(A.add(B).multiplyScalar(0.5), q, new THREE.Vector3(1, 1, 1)),
      color,
    );
  }
  build() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3));
    g.setIndex(this.i);
    return g;
  }
}
export { NOISE };
