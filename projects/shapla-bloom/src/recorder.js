// Saves a 1080 x 1920 video of the whole bloom, with the code typed underneath.
(function () {
  const COLOR = { '': '#c9d6cf', k: '#8fc7b5', n: '#f2c14e', c: '#6f8480', f: '#f0a9b8' };
  const TYPES = ['video/mp4;codecs=avc1.640028', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm'];

  window.ReelRecorder = class {
    constructor() {
      this.canvas = document.createElement('canvas');
      this.canvas.width = 1080;
      this.canvas.height = 1920;
      this.ctx = this.canvas.getContext('2d', { alpha: false });
      this.type = window.MediaRecorder && TYPES.find((t) => MediaRecorder.isTypeSupported(t));
    }

    start() {
      const chunks = [];
      this.rec = new MediaRecorder(this.canvas.captureStream(30), { mimeType: this.type, videoBitsPerSecond: 14e6 });
      this.rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      this.rec.onstop = () => {
        const link = document.createElement('a');
        link.href = URL.createObjectURL(new Blob(chunks, { type: this.type }));
        link.download = 'shapla-bloom.' + (this.type.includes('mp4') ? 'mp4' : 'webm');
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 60000);
      };
      this.rec.start(1000);
    }

    stop() { this.rec.stop(); }

    // The WebGL canvas is already 1080 x 1920 while recording.
    frame(gl, code, name) {
      const c = this.ctx, top = 1330, line = 32, rows = 16;
      c.drawImage(gl, 0, 0, 1080, 1920);
      const shade = c.createLinearGradient(0, top - 130, 0, top);
      shade.addColorStop(0, '#03070a00');
      shade.addColorStop(1, '#03070af2');
      c.fillStyle = shade;
      c.fillRect(0, top - 130, 1080, 1920 - top + 130);
      c.font = '24px "Cascadia Code", Consolas, Menlo, monospace';
      c.textBaseline = 'top';
      c.fillStyle = COLOR.n;
      c.fillText(name + '()', 72, top - 46);
      c.fillStyle = '#2b3d3d';
      c.fillRect(72, top - 8, 936, 2);
      const lines = code.split('\n'), first = Math.max(0, lines.length - rows);
      lines.slice(first).forEach((text, i) => {
        let x = 150;
        const y = top + 12 + i * line;
        c.fillStyle = '#4a5c5a';
        c.fillText(String(first + i + 1).padStart(3), 72, y);
        for (const [t, k] of window.codeTokens(text)) {
          c.fillStyle = COLOR[k];
          c.fillText(t, x, y);
          x += c.measureText(t).width;
        }
        if (first + i === lines.length - 1) { c.fillStyle = COLOR.n; c.fillRect(x + 2, y, 13, 26); }
      });
    }
  };
})();
