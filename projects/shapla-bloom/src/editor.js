// The code panel: types the shader out in time with the flower, then lets you edit it.
(function () {
  const TOKENS = /(\/\/[^\n]*)|\b(float|vec2|vec3|bool|if|else|return|Dot)\b|\b(\d+\.?\d*)\b|\b([a-zA-Z_]\w*)(?=\()/g;
  const CLASS = ['c', 'k', 'n', 'f'];
  // When each function is typed, in seconds of the animation.
  const TYPING = [['stemLine', 0, 1.1], ['stem', 1.1, 2.6], ['pad', 2.6, 4.4], ['blade', 4.4, 7.2], ['petal', 7.2, 9.4], ['stamen', 9.4, 11.8]];

  // Splits code into [text, class] pieces. Also used by the reel recorder.
  function tokens(code) {
    const out = [];
    let last = 0;
    for (const m of code.matchAll(TOKENS)) {
      if (m.index > last) out.push([code.slice(last, m.index), '']);
      out.push([m[0], CLASS[[1, 2, 3, 4].findIndex((i) => m[i] !== undefined)]]);
      last = m.index + m[0].length;
    }
    out.push([code.slice(last), '']);
    return out;
  }
  const safe = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const html = (code) => tokens(code).map(([t, c]) => (c ? `<span class="${c}">${safe(t)}</span>` : safe(t))).join('');

  window.CodePanel = class {
    constructor(source, compile) {
      this.el = Object.fromEntries(['panel', 'paint', 'edit', 'where', 'status', 'reset'].map((id) => [id, document.getElementById(id)]));
      this.original = this.source = source;
      this.compile = compile;
      this.live = false;
      this.shown = -1;
      const { edit, paint, reset } = this.el;
      edit.addEventListener('scroll', () => { if (this.live) this.sync(); });
      edit.addEventListener('input', () => {
        paint.innerHTML = html(edit.value) + '\n';
        this.sync();
        reset.hidden = edit.value === this.original;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.apply(), 250);
      });
      edit.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') edit.blur();
      });
      reset.addEventListener('click', () => { edit.value = this.original; edit.dispatchEvent(new Event('input')); });
      this.plan();
    }

    sync() { this.el.paint.scrollTop = this.el.edit.scrollTop; this.el.paint.scrollLeft = this.el.edit.scrollLeft; }

    say(text, bad) { this.el.status.textContent = text; this.el.status.classList.toggle('bad', !!bad); }

    apply() {
      const code = this.el.edit.value;
      try {
        this.compile(code);
        this.source = code;
        this.plan();
        this.say(code === this.original ? 'Edit a number to change the flower' : 'Running your version');
      } catch (err) {
        const m = /ERROR: \d+:(\d+): (.*)/.exec(err.message);
        this.say(m ? `Line ${m[1]}: ${m[2]}` : err.message.split('\n')[0], true);
      }
    }

    // Finds where each function ends, so typing stays in step even after edits.
    plan() {
      let from = 0;
      this.steps = TYPING.map(([name, t0, t1], i) => {
        const next = TYPING[i + 1];
        let to = next ? this.source.search(new RegExp(`\\b(vec3|Dot) ${next[0]}\\(`)) : this.source.length;
        if (to < from) to = from;
        const step = { name, t0, t1, from, to };
        from = to;
        return step;
      });
    }

    at(T) {
      const s = this.steps.find((x) => T < x.t1) || this.steps[this.steps.length - 1];
      const part = Math.min(1, Math.max(0, (T - s.t0) / (s.t1 - s.t0)));
      return { name: s.name, chars: Math.floor(s.from + (s.to - s.from) * part) };
    }

    // True while someone is typing in the panel, so the animation leaves it alone.
    get busy() { return document.activeElement === this.el.edit; }

    update(T) {
      const { name, chars } = this.at(T), { edit, paint, where } = this.el;
      const done = chars >= this.source.length;
      if (done) {
        if (this.live) return;
        this.live = true;
        edit.readOnly = false;
        edit.value = this.source;
        paint.innerHTML = html(this.source) + '\n';
        edit.scrollTop = edit.scrollHeight;
        this.sync();
        where.textContent = 'flower.glsl';
        this.say(this.source === this.original ? 'Edit a number to change the flower' : 'Running your version');
        return;
      }
      if (this.live || this.shown < 0) {
        this.live = false;
        edit.readOnly = true;
        edit.value = '';
        this.say('');
      }
      if (chars === this.shown) return;
      this.shown = chars;
      where.textContent = name + '()';
      paint.innerHTML = html(this.source.slice(0, chars)) + '<span class="caret"></span>';
      paint.scrollTop = paint.scrollHeight;
      paint.scrollLeft = 0;
    }
  };
  window.codeTokens = tokens;
})();
