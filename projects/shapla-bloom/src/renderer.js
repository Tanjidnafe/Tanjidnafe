// WebGL2 drawing: the points, their reflection, then a soft glow on top.
(function () {
  const HEAD = `#version 300 es
precision highp float;
layout(location=0) in vec4 aPlace;
layout(location=1) in vec2 aExtra;
uniform mat4 uView;
uniform vec3 EYE, TINT, TIP;
uniform float T, CLOCK, uScale, uMirror, uDensity;
uniform vec2 uShift;
uniform vec3 uRipple;
out vec3 vColor;
const float PI = 3.14159265, TAU = 6.2831853, WATER = -0.62;
float id, ring, rnd;
struct Dot { vec3 pos; vec3 nor; vec3 col; float show; };
float ease(float a, float b, float x) { return smoothstep(a, b, x); }
#line 1
`;
  const TAIL = `
Dot waterDot(float u, float v) {
  float r = 4.6 * sqrt(u), a = v * TAU;
  vec2 q = vec2(cos(a), sin(a)) * r;
  float ring1 = sin(r * 15.0 - CLOCK * 1.7) * exp(-r * 0.9);
  float d = distance(q, uRipple.xy), age = CLOCK - uRipple.z;
  float ring2 = sin((d - age * 0.9) * 20.0) * exp(-abs(d - age * 0.9) * 5.0) * exp(-age * 0.8);
  float wave = ring1 + 1.6 * ring2 + 0.35 * sin(q.x * 5.0 + CLOCK) * sin(q.y * 6.0 - CLOCK * 0.8);
  vec3 c = mix(vec3(0.012, 0.05, 0.065), vec3(0.16, 0.36, 0.40), smoothstep(0.1, 1.1, wave));
  c *= smoothstep(4.6, 1.2, r) * ease(0.0, 2.5, T);
  return Dot(vec3(q.x, WATER + 0.012 * wave, q.y), vec3(0, 1, 0), c, 1.0);
}
Dot dustDot(float u, float v) {
  float t = CLOCK * 0.05 + rnd * 9.0;
  vec3 p = vec3((u - 0.5) * 5.0 + 0.3 * sin(t * 3.0 + id), fract(v + t * 0.3) * 2.6 - 0.6, (rnd - 0.5) * 5.0);
  float glow = 0.35 + 0.35 * sin(CLOCK * 1.5 + id);  // Hidden when dim, or it would be a black speck.
  return Dot(p, vec3(0, 1, 0), vec3(0.75, 0.66, 0.38) * glow, glow < 0.3 ? 0.0 : ease(1.0, 4.0, T));
}
void main() {
  float u = aPlace.x, v = aPlace.y, kind = aExtra.y;
  id = aPlace.z; ring = aPlace.w; rnd = aExtra.x;
  Dot d;
  float size = 0.0125;
  if (kind < 0.5) d = stem(u, v);
  else if (kind < 1.5) { d = pad(u, v); size = 0.019; }
  else if (kind < 2.5) d = petal(u, v);
  else if (kind < 3.5) { d = stamen(u, v); size = 0.009; }
  else if (kind < 4.5) { d = waterDot(u, v); size = 0.010; }
  else { d = dustDot(u, v); size = 0.012; }

  vec3 c = d.col;
  if (kind < 3.5) {
    vec3 eye = normalize(EYE - d.pos), key = normalize(vec3(-0.15, 0.80, 0.75));
    float side = sign(dot(d.nor, eye) + 1e-4);
    vec3 n = d.nor * side;
    float lit = max(dot(n, key), 0.0);
    float through = max(-dot(n, key), 0.0) * (kind > 1.5 && kind < 2.5 ? 0.45 : 0.1);
    float rim = pow(1.0 - abs(dot(d.nor, eye)), 3.0);
    c *= vec3(0.24, 0.27, 0.31) + vec3(1.0, 0.95, 0.86) * (0.86 * lit + through) + vec3(0.35, 0.45, 0.5) * rim * 0.5;
    c *= 0.86 + 0.28 * rnd;
    c *= mix(0.16, 1.0, smoothstep(WATER - 0.7, WATER + 0.02, d.pos.y));
  }
  vec3 p = d.pos;
  bool drop = d.show < 0.004;
  if (uMirror > 0.5) {
    drop = drop || kind > 3.5 || (kind > 0.5 && kind < 1.5) || p.y < WATER;
    p.y = 2.0 * WATER - p.y;
    p.x += 0.02 * sin(p.y * 24.0 + CLOCK * 2.0);
    c *= 0.20 * vec3(0.7, 0.95, 1.0);
  }
  gl_Position = uView * vec4(p, 1.0);
  gl_Position.xy += uShift * gl_Position.w;
  gl_PointSize = max(size * uDensity * uScale / gl_Position.w, 1.0);
  if (drop) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  vColor = c;
}`;
  const DOT_FS = `#version 300 es
precision mediump float;
in vec3 vColor; out vec4 o;
void main() { vec2 q = gl_PointCoord - 0.5; if (dot(q, q) > 0.25) discard; o = vec4(vColor, 1.0); }`;
  const FULL_VS = `#version 300 es
out vec2 uv;
void main() { uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0); }`;
  const BLUR_FS = `#version 300 es
precision mediump float;
in vec2 uv; out vec4 o; uniform sampler2D uTex; uniform vec2 uStep; uniform float uCut;
void main() {
  vec3 s = vec3(0); float w[5] = float[](0.227, 0.194, 0.121, 0.054, 0.016);
  for (int i = -4; i <= 4; i++) s += max(texture(uTex, uv + uStep * float(i)).rgb - uCut, 0.0) * w[abs(i)];
  o = vec4(s, 1.0);
}`;
  const MIX_FS = `#version 300 es
precision mediump float;
in vec2 uv; out vec4 o; uniform sampler2D uTex, uGlow;
void main() {
  vec3 c = texture(uTex, uv).rgb + texture(uGlow, uv).rgb * 0.9;
  c = c / (1.0 + 0.12 * c);
  o = vec4(pow(c, vec3(0.92)), 1.0);
}`;

  const TINTS = {
    white: { tint: [0.97, 0.94, 0.90], tip: [1.0, 0.80, 0.86] },
    red: { tint: [0.86, 0.10, 0.30], tip: [1.0, 0.34, 0.50] },
    blue: { tint: [0.42, 0.50, 0.95], tip: [0.66, 0.60, 1.0] },
  };

  function lookAt(eye, at, fov, aspect) {
    const sub = (a, b) => a.map((x, i) => x - b[i]);
    const unit = (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); };
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const z = unit(sub(eye, at)), x = unit(cross([0, 1, 0], z)), y = cross(z, x);
    const f = 1 / Math.tan(fov / 2), near = 0.1, far = 30, k = 1 / (near - far);
    const V = [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1];
    const P = [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (near + far) * k, -1, 0, 0, 2 * near * far * k, 0];
    const M = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++)
      for (let i = 0; i < 4; i++) M[c * 4 + r] += P[i * 4 + r] * V[c * 4 + i];
    return M;
  }

  window.Renderer = class {
    constructor(canvas) {
      const gl = (this.gl = canvas.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true }));
      if (!gl) throw new Error('This page needs WebGL2. Try a current version of Chrome, Edge or Firefox.');
      this.canvas = canvas;
      const points = window.buildPoints();
      this.count = points.count;
      this.cloud = gl.createVertexArray();
      gl.bindVertexArray(this.cloud);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, points.data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 24, 0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 24, 16);
      this.empty = gl.createVertexArray();
      this.blur = this.program(FULL_VS, BLUR_FS);
      this.mix = this.program(FULL_VS, MIX_FS);
      this.tint = 'white';
      this.detail = 1;
    }

    program(vs, fs) {
      const gl = this.gl, p = gl.createProgram();
      for (const [type, source] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
        const s = gl.createShader(type);
        gl.shaderSource(s, source);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
          const log = gl.getShaderInfoLog(s) || 'The shader did not compile.';
          gl.deleteShader(s);
          gl.deleteProgram(p);
          throw new Error(log);
        }
        gl.attachShader(p, s);
        gl.deleteShader(s);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || 'The shader did not link.');
      const names = new Map();
      return { p, at: (n) => (names.has(n) || names.set(n, gl.getUniformLocation(p, n)), names.get(n)) };
    }

    // Throws if the code is broken. The last good flower then stays on screen.
    setFlower(source) {
      const next = this.program(HEAD + source + TAIL, DOT_FS);
      if (this.flower) this.gl.deleteProgram(this.flower.p);
      this.flower = next;
    }

    target(w, h, depth) {
      const gl = this.gl, tex = gl.createTexture(), fb = gl.createFramebuffer();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, w, h);
      for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      let rb = null;
      if (depth) {
        rb = gl.createRenderbuffer();
        gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
        gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
      }
      return { tex, fb, rb, w, h };
    }

    resize(w, h) {
      if (this.scene && this.scene.w === w && this.scene.h === h) return;
      const gl = this.gl;
      for (const t of [this.scene, this.a, this.b]) if (t) {
        gl.deleteTexture(t.tex); gl.deleteFramebuffer(t.fb); if (t.rb) gl.deleteRenderbuffer(t.rb);
      }
      this.canvas.width = w;
      this.canvas.height = h;
      this.scene = this.target(w, h, true);
      const sw = Math.max(1, w >> 2), sh = Math.max(1, h >> 2);
      this.a = this.target(sw, sh);
      this.b = this.target(sw, sh);
    }

    // view: { yaw, pitch, dist, shift: [x, y], fit, ripple: [x, z, time] }
    draw(T, clock, view) {
      const gl = this.gl, { w, h } = this.scene, at = [0, 0.08, 0];
      const flat = Math.cos(view.pitch) * view.dist;
      const eye = [Math.sin(view.yaw) * flat, at[1] + Math.sin(view.pitch) * view.dist, Math.cos(view.yaw) * flat];
      const fov = 2 * Math.atan(Math.tan(0.36) / view.fit);
      const M = (this.matrix = lookAt(eye, at, fov, w / h));
      const f = this.flower, colour = TINTS[this.tint];

      gl.bindFramebuffer(gl.FRAMEBUFFER, this.scene.fb);
      gl.viewport(0, 0, w, h);
      gl.enable(gl.DEPTH_TEST);
      gl.clearColor(0.010, 0.026, 0.036, 1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(f.p);
      gl.bindVertexArray(this.cloud);
      gl.uniformMatrix4fv(f.at('uView'), false, M);
      gl.uniform3fv(f.at('EYE'), eye);
      gl.uniform3fv(f.at('TINT'), colour.tint);
      gl.uniform3fv(f.at('TIP'), colour.tip);
      gl.uniform1f(f.at('T'), T);
      gl.uniform1f(f.at('CLOCK'), clock);
      gl.uniform1f(f.at('uScale'), h / (2 * Math.tan(fov / 2)) * 1.0);
      gl.uniform1f(f.at('uDensity'), 1 / Math.sqrt(this.detail));
      gl.uniform2fv(f.at('uShift'), view.shift);
      gl.uniform3fv(f.at('uRipple'), view.ripple);
      const n = Math.floor(this.count * this.detail);
      gl.uniform1f(f.at('uMirror'), 1);
      gl.drawArrays(gl.POINTS, 0, Math.floor(n * 0.7));
      gl.uniform1f(f.at('uMirror'), 0);
      gl.drawArrays(gl.POINTS, 0, n);

      gl.disable(gl.DEPTH_TEST);
      gl.bindVertexArray(this.empty);
      gl.activeTexture(gl.TEXTURE0);
      gl.useProgram(this.blur.p);
      gl.viewport(0, 0, this.a.w, this.a.h);
      const pass = (from, to, x, y, cut) => {
        gl.bindFramebuffer(gl.FRAMEBUFFER, to.fb);
        gl.bindTexture(gl.TEXTURE_2D, from.tex);
        gl.uniform2f(this.blur.at('uStep'), x / this.a.w, y / this.a.h);
        gl.uniform1f(this.blur.at('uCut'), cut);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      };
      pass(this.scene, this.a, 1, 0, 0.62);
      pass(this.a, this.b, 0, 1, 0);
      pass(this.b, this.a, 2.4, 0, 0);
      pass(this.a, this.b, 0, 2.4, 0);

      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, w, h);
      gl.useProgram(this.mix.p);
      gl.bindTexture(gl.TEXTURE_2D, this.scene.tex);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, this.b.tex);
      gl.uniform1i(this.mix.at('uTex'), 0);
      gl.uniform1i(this.mix.at('uGlow'), 1);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.activeTexture(gl.TEXTURE0);
    }
  };
})();
