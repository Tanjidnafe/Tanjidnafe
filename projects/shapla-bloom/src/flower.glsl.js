// The flower itself. This string is both the code shown on screen and the code
// the graphics card runs, so editing it in the page really changes the flower.
//
// Each point has: u, v (0..1 position on its part), id (which petal, stamen or
// pad it belongs to), ring (which circle of petals) and rnd (a random number).
// T is the time in the animation, in seconds. CLOCK never stops.
window.FLOWER_GLSL = `// The stem grows up through the water.
vec3 stemLine(float h) {
  float bend = 0.30 * sin((1.0 - h) * 2.3);
  float sway = 0.035 * h * sin(CLOCK * 0.7 + h * 2.0);
  return vec3(bend + sway, mix(-2.7, 0.0, h), 0.4 * bend);
}

Dot stem(float u, float v) {
  float grow = ease(0.0, 2.8, T);
  float a = v * TAU;
  float h = u * grow;
  float thick = 0.044 * (1.0 + 0.25 * h);
  thick *= mix(1.0, sqrt(max(1.0 - u, 0.0) * 12.0),
               step(0.917, u) * (1.0 - ease(4.0, 5.0, T)));
  vec3 n = vec3(cos(a), 0.0, sin(a));
  vec3 green = mix(vec3(0.20, 0.30, 0.10),
                   vec3(0.42, 0.62, 0.22), h);
  green *= 0.85 + 0.3 * sin(a * 9.0) * rnd;
  return Dot(stemLine(h) + n * thick, n, green, 1.0);
}

// Round leaves unroll on the surface.
Dot pad(float u, float v) {
  float open = ease(2.4 + id * 0.35, 4.6 + id * 0.35, T);
  float a = (v - 0.5) * (TAU - 0.34);
  float r = sqrt(u);
  float size = 0.98 - 0.17 * id;
  float edge = 1.0 + 0.022 * sin(a * 34.0);
  vec2 c = id < 0.5 ? vec2(-1.12, -0.42)
         : id < 1.5 ? vec2(1.30, -0.30)
         : id < 2.5 ? vec2(0.78, 1.12)
                    : vec2(0.25, -1.62);
  float turn = a * open + id * 2.1;
  vec2 q = c + vec2(cos(turn), sin(turn)) * r * size * edge * open;
  float lift = 0.03 + 0.05 * pow(r, 6.0)
             + 0.012 * sin(CLOCK + q.x * 3.0);
  float vein = pow(abs(cos(a * 7.0)), 40.0) * (1.0 - 0.5 * r);
  vec3 leaf = mix(vec3(0.07, 0.24, 0.13),
                  vec3(0.20, 0.42, 0.16), r * r);
  leaf = mix(leaf, vec3(0.45, 0.62, 0.30), 0.55 * vein);
  leaf = mix(leaf, vec3(0.42, 0.16, 0.14),
             smoothstep(0.93, 1.0, r) * 0.7);
  vec3 n = normalize(vec3(-cos(turn) * r * 0.25, 1.0,
                          -sin(turn) * r * 0.25));
  return Dot(vec3(q.x, WATER + lift, q.y), n, leaf, open);
}

// One petal: a pointed blade, bent along its length.
// Closed, it curls over into a bud. Open, it lies back.
vec3 blade(float s, float w, float open) {
  float size = (1.16 - 0.10 * ring) * ease(3.9, 6.6, T);
  float lean = mix(0.86, 0.08 + 0.185 * ring, open);
  float curl = mix(1.30, 0.42, open);
  float a = lean + curl * s;
  float r = (sin(a) - sin(lean)) / curl * size;
  float y = (cos(lean) - cos(a)) / curl * size;
  float wide = 0.215 * size
             * pow(sin(PI * pow(s, 0.72)), 0.85) * w;
  float wrap = mix(0.24, 0.42, open);
  float in_ = wrap * (1.0 - cos(wide / wrap));
  vec3 p = vec3(r - in_ * sin(a), y + in_ * cos(a),
                wrap * sin(wide / wrap));
  p.x += ring < 0.5 ? 0.092 : 0.045 - 0.006 * ring;
  float count = ring < 0.5 ? 4.0 : ring > 3.5 ? 6.0 : 8.0;
  float around = TAU * (id + 0.5 * mod(ring, 2.0)) / count
               + ring * 0.13;
  return vec3(p.x * cos(around) - p.z * sin(around), p.y,
              p.x * sin(around) + p.z * cos(around));
}

Dot petal(float u, float v) {
  float open = ease(7.0 + ring * 0.45, 10.6 + ring * 0.5, T);
  open += 0.012 * sin(CLOCK * 0.9 + id + ring);
  float w = v * 2.0 - 1.0;
  vec3 p = blade(u, w, open);
  vec3 n = normalize(cross(blade(u, w + 0.02, open) - p,
                           blade(u + 0.01, w, open) - p));
  float vein = 0.5 + 0.5 * cos(w * 26.0);
  vec3 tone = mix(TINT * 0.80, TINT, smoothstep(0.0, 0.5, u));
  tone = mix(tone, TIP, smoothstep(0.55, 1.0, u) * 0.75);
  tone *= 0.88 + 0.12 * vein;
  bool outside = dot(n, EYE - p) < 0.0;
  if (ring < 0.5 && outside)
    tone = mix(vec3(0.23, 0.36, 0.13), vec3(0.42, 0.30, 0.20),
               0.5 * vein * u);
  tone *= mix(0.42, 1.0, smoothstep(0.0, 0.42, u));
  return Dot(stemLine(1.0) + p, n, tone, ease(3.9, 4.4, T));
}

// Golden threads in the middle, set out like sunflower seeds.
Dot stamen(float u, float v) {
  float up = ease(9.0 + 0.01 * id, 11.2 + 0.01 * id, T);
  float k = id / 110.0;
  float a = id * 2.39996;
  float r = 0.17 * sqrt(k);
  float tall = (0.42 - 0.10 * k) * up;
  float lean = 0.55 * k * u * u - 0.16 * k * u * u * u;
  float thick = 0.007 + 0.008 * smoothstep(0.55, 0.8, u);
  float b = v * TAU;
  vec3 out_ = vec3(cos(a), 0.0, sin(a));
  vec3 n = vec3(cos(b), 0.25, sin(b));
  vec3 p = out_ * (r + lean * tall) + n * thick;
  p.y += 0.05 + tall * u;
  vec3 gold = mix(vec3(0.80, 0.42, 0.06),
                  vec3(1.00, 0.80, 0.22), u);
  return Dot(stemLine(1.0) + p, normalize(n), gold * 1.15, up);
}
`;
