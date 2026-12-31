// Builds the cloud of points once. The shader decides where each one goes.
// Layout per point: u, v, id, ring, rnd, kind.
(function () {
  const KIND = { stem: 0, pad: 1, petal: 2, stamen: 3, water: 4, dust: 5 };
  const RINGS = [4, 8, 8, 8, 6];

  // Small seeded generator, so the flower looks the same on every visit.
  function random(seed) {
    return () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Put more points where the petal is wide, so the density is even.
  function alongPetal(rnd) {
    for (;;) {
      const s = 0.004 + rnd() * 0.985;
      const width = Math.pow(Math.sin(Math.PI * Math.pow(s, 0.72)), 0.85);
      if (rnd() < width + 0.03) return s;
    }
  }

  window.buildPoints = function () {
    const rnd = random(1971);
    const rows = [];
    const add = (kind, u, v, id, ring) => rows.push([u, v, id, ring, rnd(), kind]);

    for (let i = 0; i < 22000; i++) add(KIND.stem, rnd(), rnd(), 0, 0);
    [60000, 42000, 29000, 19000].forEach((n, id) => {
      for (let i = 0; i < n; i++) add(KIND.pad, rnd(), rnd(), id, 0);
    });
    RINGS.forEach((count, ring) => {
      for (let id = 0; id < count; id++)
        for (let i = 0; i < (ring ? 9000 - ring * 600 : 22000); i++) add(KIND.petal, alongPetal(rnd), rnd(), id, ring);
    });
    for (let id = 0; id < 110; id++)
      for (let i = 0; i < 260; i++) add(KIND.stamen, rnd(), rnd(), id, 0);
    for (let i = 0; i < 60000; i++) add(KIND.water, rnd(), rnd(), 0, 0);
    for (let i = 0; i < 260; i++) add(KIND.dust, rnd(), rnd(), i, 0);

    // Shuffled, so drawing only the first part thins every surface evenly.
    // That is how slower computers get a lighter version of the same picture.
    for (let i = rows.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [rows[i], rows[j]] = [rows[j], rows[i]];
    }
    const data = new Float32Array(rows.length * 6);
    rows.forEach((row, i) => data.set(row, i * 6));
    return { data, count: rows.length };
  };
})();
