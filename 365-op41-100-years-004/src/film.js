/* The film's clock.  window.seek(t) places every element for time t (seconds);
   nothing here depends on the previous frame, so any frame can be drawn alone.
   window.FILM (the timeline) is written into the page by build_page.py.

   This file is the core: helpers, the camera, captions, the label, the closing card and the effect registry.
   Every effect lives in its own file, src/fx/NN_name.js, loaded in file-name order:

     FX.add({ name, init(ctx), pose(t, pose, ctx) -> pose (optional), frame(t, ctx) });

   ctx = { F, C, S, $, stage, layers: { defs, back, watch, front }, pose, t, h: { clamp, lerp, prog, eio, eo, back, win, rnd, n2, rad },
           addCanvas(where) }
   layers.back: behind the watch, screen px.  layers.watch: inside the watch group, watch units (dial radius 15).
   layers.front: in front of the watch, screen px, under the boxes and the tag.  ctx.pose = [cx, cy, px per unit, tilt deg]. */
(function () {
  "use strict";
  const F = window.FILM, C = F.cues;
  const $ = (id) => document.getElementById(id);
  const S = {};
  F.scenes.forEach((s) => (S[s.id] = s));

  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const prog = (t, a, d) => clamp((t - a) / d);
  const eio = (u) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
  const eo = (u) => 1 - Math.pow(1 - u, 3);
  const back = (u) => 1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2);
  const win = (t, a, b, fin = 0.2, fout = 0.2) => prog(t, a, fin) * (1 - prog(t, b - fout, fout));
  const rad = (d) => (d * Math.PI) / 180;
  const n2 = (v) => (Math.round(v * 100) / 100).toString();
  // the same pseudo-random number for the same index on every frame
  const rnd = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };

  const FX = { list: [], add(m) { this.list.push(m); } };
  window.FX = FX;
  const ctx = { F, C, S, $, stage: null, layers: {}, pose: null, t: 0, h: { clamp, lerp, prog, eio, eo, back, win, rnd, n2, rad } };
  // a canvas the size of the frame: "above" sits over the drawing and under logo and captions, "below" under the drawing
  ctx.addCanvas = function (where, id) {
    const c = document.createElement("canvas");
    c.width = 1080; c.height = 1920; if (id) c.id = id;
    c.style.cssText = "left:0;top:0;width:1080px;height:1920px;pointer-events:none";
    ctx.stage.insertBefore(c, where === "below" ? $("art") : $("logo"));
    return c;
  };

  const INK = [21, 25, 20], GREEN = [50, 80, 70], BLUE = [39, 72, 138], GREY = [105, 101, 94];
  const mix = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
  const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;

  // ------------------------------------------------------------------ the watch on the page
  // centre x, centre y, pixels per unit (the dial's radius is 15 units), tilt in degrees
  const POSE = {
    s1: [520, 1150, 20.5, 0],                                // the whole watch
    s2: [520, 1150, 22.0, 0],                                // "did you see it?": the loupe goes looking
    s3: [540, 330, 56.0, 0],                                 // down at 6: the usual words
    s4: [540, 250, 62.0, 0],                                 // the same place: this year's words
    s5: [520, 1180, 19.5, 0],                                // the whole watch again, and the water comes
    s6: [500, 1150, 19.0, -7],
  };
  function poseOf(i, t) {
    const sc = F.scenes[i], p = POSE[sc.id];
    const u = (t - sc.t0) / (sc.t1 - sc.t0);                 // a slow push-in: nothing ever stands still
    return [p[0], p[1], p[2] * (1 + 0.025 * u), p[3]];
  }
  function watchPose(t) {
    let j = 0;
    for (let i = 0; i < F.scenes.length; i++) if (t >= F.scenes[i].t0 - 0.1) j = i;
    const cur = poseOf(j, t);
    if (j === 0) return cur;
    const w = eio(prog(t, F.scenes[j].t0 - 0.1, 0.75));
    if (w >= 1) return cur;
    const prev = poseOf(j - 1, t);
    // zooms are blended in the logarithm of the scale, so a big zoom keeps an even speed
    return cur.map((v, k) => (k === 2 ? Math.exp(lerp(Math.log(prev[k]), Math.log(v), w)) : lerp(prev[k], v, w)));
  }

  // ------------------------------------------------------------------ captions and the label
  let words = [];
  function init() {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      ph._el = $(ph.id);
      ph._w = [].concat(...ph.lines);
      ph._w.forEach((w) => { w._el = $(w.id); });
      let wmax = 0;                                           // long lines are set smaller
      ph._el.querySelectorAll(".ln").forEach((ln) => {
        let lo = 1e9, hi = -1e9;
        ln.querySelectorAll(".w").forEach((s) => { const b = s.getBoundingClientRect(); lo = Math.min(lo, b.left); hi = Math.max(hi, b.right); });
        wmax = Math.max(wmax, hi - lo);
      });
      const k = Math.min(1, 960 / wmax);
      if (k < 1) ph._el.style.fontSize = (ph._el.classList.contains("big") ? 212 : 89) * k + "px";
      words = words.concat(ph._w);
    }));
    $("end-paper").src = $("paper").src;
    $("end-logo").src = $("logo").src;
    ctx.stage = $("stage");
    ctx.layers = { defs: $("fx-defs"), back: $("fx-back"), watch: $("fx-watch"), front: $("fx-front") };
    FX.list.forEach((m) => { if (m.init) run(m, "init", () => m.init(ctx)); });
  }
  function run(m, what, fn) {
    try { return fn(); } catch (e) { throw new Error(`fx ${m.name} (${what}): ${e.message}`); }
  }

  function captions(t) {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      const el = ph._el;
      if ((t < ph.t0 - 0.08 && ph._w[0] !== words[0]) || t >= ph.t1) { el.style.opacity = 0; return; }
      const out = prog(t, ph.t1 - 0.25, 0.16);
      el.style.opacity = 1 - out;
      const ws = ph._w;
      // the opening question is whole on the first frame, in grey; each word takes its colour when it is spoken
      const hook = ws[0] === words[0];
      for (let i = 0; i < ws.length; i++) {
        const w = ws[i];
        const a = eo(prog(t, w.t - 0.06, 0.24));
        const next = i + 1 < ws.length ? ws[i + 1].t : w.t + 0.62;
        const k = prog(t, next - 0.04, 0.18);                 // the newest word is green, then it settles
        let col = w.col === "b" ? BLUE : mix(GREEN, INK, k);
        if (hook) col = mix(GREY, col, w === words[0] ? 1 : a);
        col = mix(col, GREY, out);
        const st = w._el.style;
        const v = hook ? 1 : a;
        st.opacity = v;
        st.filter = v < 0.995 ? `blur(${((1 - v) * 13).toFixed(2)}px)` : "none";
        st.transform = `translateY(${((1 - v) * 9).toFixed(2)}px)`;
        st.color = rgb(col);
      }
    }));
  }
  function label(t) {
    let j = 0;
    for (let i = 0; i < F.scenes.length; i++) if (t >= F.scenes[i].t0 - 0.02) j = i;
    const sc = F.scenes[j], el = $("label");
    const a = j === 0 ? 1 : prog(t, sc.t0 - 0.02, 0.24);
    const o = j === F.scenes.length - 1 ? 1 : 1 - prog(t, sc.t1 - 0.16, 0.14);
    if (el.textContent !== sc.label) el.textContent = sc.label;
    el.style.opacity = a * o;
    el.style.transform = `translateY(${((1 - eo(a)) * 7).toFixed(2)}px)`;
  }

  // ------------------------------------------------------------------ one frame
  function seek(t) {
    let pose = watchPose(t);
    FX.list.forEach((m) => { if (m.pose) pose = run(m, "pose", () => m.pose(t, pose, ctx)) || pose; });
    ctx.pose = pose; ctx.t = t;
    $("watch").setAttribute("transform", `translate(${n2(pose[0])},${n2(pose[1])}) rotate(${n2(pose[3])}) scale(${pose[2].toFixed(4)})`);
    FX.list.forEach((m) => { if (m.frame) run(m, "frame", () => m.frame(t, ctx)); });

    captions(t);
    label(t);

    // ---- the closing card
    const e = prog(t, F.end0, 0.32);
    $("end").style.opacity = e;
    if (e > 0) {
      const u = t - F.end0;
      $("end-logo").style.transform = `scale(${(0.95 + 0.05 * eo(prog(u, 0, 0.9)) + 0.014 * u).toFixed(4)})`;
      $("end-logo").style.opacity = prog(u, 0.08, 0.3);
      $("end-rule").style.transform = `scaleX(${eo(prog(u, 0.32, 0.5)).toFixed(3)})`;
      $("end-handle").style.opacity = prog(u, 0.55, 0.3);
      const ca2 = eo(prog(u, 0.75, 0.35));
      $("end-cta").style.opacity = ca2;
      $("end-cta").style.transform = `translateY(${((1 - ca2) * 14).toFixed(2)}px)`;
    }
  }

  window.initFilm = async function () {
    await Promise.all([
      document.fonts.load('700 89px "Rubik"', "ساعة"), document.fonts.load('700 89px "Rubik"', "ROLEX 321"),
      document.fonts.load('500 20px "JetBrains Mono"', "A"), document.fonts.load('700 20px "JetBrains Mono"', "A"),
      document.fonts.load('800 20px "JetBrains Mono"', "A"),
    ]);
    await document.fonts.ready;
    await Promise.all([...document.images].map((im) => (im.complete ? 0 : new Promise((r) => { im.onload = r; im.onerror = r; }))));
    init();
    seek(0);
    return { duration: F.duration, fps: F.fps };
  };
  window.seek = seek;
})();
