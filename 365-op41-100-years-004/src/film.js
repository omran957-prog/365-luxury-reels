/* The film's clock.  window.seek(t) places every element for time t (seconds);
   nothing here depends on the previous frame, so any frame can be drawn alone.
   window.FILM (the timeline) is written into the page by build_page.py.

   This file is the core: helpers, the camera, captions, the label, the closing card and the effect registry.
   Every effect lives in its own file, src/fx/NN_name.js, loaded in file-name order:

     FX.add({ name, init(ctx) (may be async: it is awaited), pose(t, pose, ctx) -> pose (optional), frame(t, ctx) });

   ctx = { F, C, S, T, $, stage, layers: { defs, back, watch, front }, pose, t, shared, cam, TOP,
           h: { clamp, lerp, prog, eio, eo, back, win, rnd, n2, rad, kick, spring, scr }, addCanvas(where) }
   layers.back: behind the watch, screen px.  layers.watch: inside the watch group, watch units (dial radius 15).
   layers.front: in front of the watch, screen px, under the boxes and the tag.  ctx.pose = [cx, cy, px per unit, tilt deg].
   ctx.T       every moment the effects share, worked out once from the cues and the scenes (the table below is the only place).
   ctx.shared  what one effect publishes for another (ctx.shared.water, ctx.shared.breach); filled by the effects in init.
   ctx.cam     poseOf(sceneId, t): that scene's own pose with its slow push-in;  core(t): the camera before any effect's pose().
   ctx.TOP     [594, 630]: the ramp of #top-mask in screen px.  Above it is paper for logo, label, captions and handle.

   The core writes the transform of #watch and nothing else on the watch: never its opacity or filter, never an id inside #w.
   The label goes by what the picture shows (LABEL below): THE USUAL DIAL from T.flip1_0 until T.flip2_land + 0.05, the
   window in which the paper flaps with the usual words exist.
   seek(t) is a pure function of t.  Every time comes from C, S, F.end0 or T, never from a literal second. */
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
  // a knock that rings out: 0 at x = 0, swings at f Hz, dies with damping z (0 < z < 1); x in seconds since the knock
  const kick = (x, f, z) => {
    if (!(x > 0)) return 0;
    z = clamp(z, 0, 0.999);
    return Math.exp(-z * 2 * Math.PI * f * x) * Math.sin(2 * Math.PI * f * Math.sqrt(1 - z * z) * x);
  };
  // a spring let go at x = 0: goes from 0 to 1, overshooting when z is small
  const spring = (x, f, z) => {
    if (!(x > 0)) return 0;
    z = clamp(z, 0, 0.999);
    const w = 2 * Math.PI * f, wd = w * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w * x) * (Math.cos(wd * x) + ((z * w) / wd) * Math.sin(wd * x));
  };
  // where the watch point (ux, uy), in watch units, is on the screen for a camera pose
  const scr = (pose, ux, uy) => {
    const a = rad(pose[3]), c = Math.cos(a), s = Math.sin(a);
    return [pose[0] + (ux * c - uy * s) * pose[2], pose[1] + (ux * s + uy * c) * pose[2]];
  };

  const FX = { list: [], add(m) { this.list.push(m); } };
  window.FX = FX;
  // ------------------------------------------------------------------ the moments the effects share
  // The single timing table.  Everything hangs on the cues (C.<name>: when that word is said) and on the scenes
  // (S.<id>.t0 / t1), so the film survives a new voice timing.  The numbers are offsets in seconds, never clock times.
  const T = (function () {
    const T = {};
    T.A = S.s1.t0 - 0.1;                                      // frame 0
    T.breach = T.A + 0.40;                                    // the water tears open
    T.breachEnd = Math.min(T.A + 1.5, C.any);
    T.lean0 = Math.max(S.s1.t0 + 0.28 * (S.s1.t1 - S.s1.t0), T.breachEnd);   // the camera starts to lean in
    T.glint = S.s1.t1 - 0.5;                                  // the tiny words at 6 flash once
    T.loupeIn = S.s2.t0 - 0.15;
    T.loupeLand = S.s3.t0 - 0.30;
    T.swallow0 = S.s3.t0 - 0.04;                              // the lens grows past the frame
    T.swallowD = 0.46;                                        // (a length, not a moment)
    T.lensOff0 = S.s3.t0 + 0.66;
    T.lensOff1 = S.s3.t0 + 0.78;
    T.flip1_0 = C.swiss - 0.39;                               // the paper flaps start to fall: SWISS MADE
    T.flip1_land = C.swiss + 0.04;
    T.flip2_land = C.hundred + 0.10;                          // the last flap has lifted: 100 YEARS
    T.flip2_0 = Math.max(S.s4.t0 + 0.1, T.flip2_land - 0.67);
    T.crownMacro = C.water - C.seal >= 1.1;                   // is there time for the close-up of the crown?
    T.crownIn0 = S.s5.t0 - 0.1;
    T.screw0 = C.seal + 0.08;
    T.seat = C.seal + 0.52 * (C.water - C.seal);              // the crown is home
    T.crownBack0 = T.seat + 0.12;
    T.crownBack1 = Math.max(T.crownBack0 + 0.35, C.water - 0.12);
    T.water0 = C.water - 0.25;                                // the waterline enters the frame
    T.waterFull = T.water0 + 1.25;
    T.drain0 = S.s6.t0 - 0.2;
    T.drain1 = T.drain0 + 0.9;
    T.tagIn = S.s6.t0 + 0.35;
    T.stamp = S.s6.t0 + 1.0;
    T.field = C.write - 0.1;                                  // the comment field pops
    T.fly0 = C.word - 0.34;                                   // the dial's 100 leaves for the field
    T.flyLand = C.word + 0.14;
    T.send = C.send + 0.25;
    T.beadsDry = Math.min(S.s6.t0 + 3.6, T.fly0 - 0.12);
    return Object.freeze(T);
  })();
  const TOP = Object.freeze([594, 630]);                      // #top-mask: black above the first, white below the second

  const ctx = { F, C, S, T, $, stage: null, layers: {}, pose: null, t: 0, shared: {}, cam: null, TOP,
    h: { clamp, lerp, prog, eio, eo, back, win, rnd, n2, rad, kick, spring, scr } };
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
    // the same place, closer.  Its height keeps the two lines of small print (SUPERLATIVE CHRONOMETER / OFFICIALLY
    // CERTIFIED) just under the top fade, as in s3: 50 px higher and the fade cuts the upper line in half
    s4: [540, 300, 62.0, 0],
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
  // what the effects may ask the camera: a scene's own pose at any time, and the core camera before any effect's pose()
  ctx.cam = {
    poseOf(sceneId, t) {
      const i = F.scenes.findIndex((sc) => sc.id === sceneId);
      if (i < 0) throw new Error(`cam.poseOf: no scene "${sceneId}"`);
      return poseOf(i, t);
    },
    core: (t) => watchPose(t),
  };

  // ------------------------------------------------------------------ captions and the label
  let words = [];
  let end100 = null;                                          // the «100» in the closing call to action: its element and the card's type size
  let ctaTop = 0;                                             // where the call to action rests (px, from the page's style)
  let labA = null, labB = null;                               // the label's two parts: the words, and what is added to them
  async function init() {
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
    // the closing card: «100» in the call to action, quotation marks included, gets its own box, so it can turn blue
    // and pop once as one piece (the digits alone would run into their own quotation marks)
    const cta = $("end-cta");
    ctaTop = parseFloat(getComputedStyle(cta).top) || 0;
    const num = /\u00AB\s*100\s*\u00BB|100/.exec(cta.textContent);
    if (!$("end-100") && num) {
      const txt = cta.textContent;
      cta.textContent = "";
      cta.append(txt.slice(0, num.index), Object.assign(document.createElement("span"), { id: "end-100", textContent: num[0] }), txt.slice(num.index + num[0].length));
      end100 = { el: $("end-100"), em: parseFloat(getComputedStyle(cta).fontSize) };
      end100.el.style.cssText = "display:inline-block;position:relative;line-height:0";
      // its box keeps the width it has at rest and its content is centred in it, so when the number grows it spills
      // over both sides and the words either side never move
      const w = end100.el.getBoundingClientRect().width;
      end100.el.style.cssText += `;display:inline-flex;justify-content:center;white-space:nowrap;width:${w}px`;
    }
    // the label: its words, and a second part for words that are added to a label that stays (see LABEL)
    const lab = $("label");
    lab.textContent = "";
    labA = lab.appendChild(document.createElement("span"));
    labB = lab.appendChild(document.createElement("span"));
    LABEL.forEach((seg) => {
      if (seg.base === undefined) return;
      labA.textContent = seg.base; labB.textContent = seg.add;
      seg.shift = labB.getBoundingClientRect().width / 2;     // how far the first words move left when the rest joins them
    });
    labA.textContent = ""; labB.textContent = "";
    // the drawing fades out under the handle (y 565-589), so the handle is always on paper
    $("top-fade").setAttribute("y1", TOP[0]);
    $("top-fade").setAttribute("y2", TOP[1]);
    ctx.stage = $("stage");
    ctx.layers = { defs: $("fx-defs"), back: $("fx-back"), watch: $("fx-watch"), front: $("fx-front") };
    // one after the other, in file-name order; an effect may load things (textures) before the first frame
    for (const m of FX.list) {
      if (!m.init) continue;
      try { await m.init(ctx); } catch (e) { throw new Error(`fx ${m.name} (init): ${(e && e.message) || e}`); }
    }
  }
  function run(m, what, fn) {
    try { return fn(); } catch (e) { throw new Error(`fx ${m.name} (${what}): ${e.message}`); }
  }

  function captions(t) {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      const el = ph._el;
      // A phrase that is not on screen is taken out of the page, not only made transparent: its words keep the blur
      // of the last frame they were drawn in, the browser still gives each a layer, and where such a layer reaches
      // (down to the handle) changes how the things under it are blended.  A frame would then depend on the one before.
      if ((t < ph.t0 - 0.08 && ph._w[0] !== words[0]) || t >= ph.t1) { el.style.opacity = 0; el.style.display = "none"; return; }
      const out = prog(t, ph.t1 - 0.25, 0.16);
      el.style.display = "";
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
  // The label follows what the picture shows, not where the scenes start: "THE USUAL DIAL" is there exactly while
  // the paper flaps with the usual words are (T.flip1_0 to T.flip2_land + 0.05), and "THIS DIAL" only once the last
  // flap is gone.  A label takes over LABEL_LEAD before its moment, fades in over LABEL_IN; the one before it has faded
  // out over the LABEL_OUT just before.  When a label is the one before it plus more words ("AT 6 O'CLOCK" gains
  // " · THE USUAL DIAL"), nothing fades out: the first words slide left to make room and the new ones fade in beside them.
  const LABEL_LEAD = 0.02, LABEL_IN = 0.24, LABEL_OUT = 0.12, LABEL_SLIDE0 = 0.10, LABEL_ADD = 0.20;
  const LABEL = (function () {
    const seg = [
      { t: S.s1.t0, text: S.s1.label },
      { t: S.s2.t0, text: S.s2.label },
      { t: S.s3.t0, text: S.s3.label.split(" \u00B7 ")[0] },                // AT 6 O'CLOCK
      { t: T.flip1_0, text: S.s3.label },                                   // ... · THE USUAL DIAL, as the flaps start to fall
      { t: T.flip2_land + 0.05 + LABEL_LEAD, text: S.s4.label },            // 2026 · THIS DIAL: its words replace the others exactly when the last flap is gone
      { t: S.s5.t0 + 0.3, text: S.s5.label },                               // a little late, so that THIS DIAL can be read
      { t: S.s6.t0, text: S.s6.label },
    ];
    for (let i = 1; i < seg.length; i++) {
      seg[i].t = Math.max(seg[i].t, seg[i - 1].t);                          // whatever the voice does, in order
      const before = seg[i - 1].text;
      if (seg[i].text.startsWith(before)) { seg[i].base = before; seg[i].add = seg[i].text.slice(before.length); seg[i].shift = 0; }
    }
    return seg;
  })();
  function label(t) {
    let j = 0;
    for (let i = 0; i < LABEL.length; i++) if (t >= LABEL[i].t - LABEL_LEAD) j = i;
    const seg = LABEL[j], next = LABEL[j + 1];
    const grows = seg.base !== undefined, nextGrows = !!next && next.base !== undefined;
    const born = grows ? j - 1 : j;                                         // the label whose first words these are
    const a = born === 0 ? 1 : prog(t, LABEL[born].t - LABEL_LEAD, LABEL_IN);
    const o = !next || nextGrows ? 1 : 1 - prog(t, next.t - LABEL_LEAD - LABEL_OUT, LABEL_OUT);
    let x = 0, addOn = 1;
    if (grows) {                                                            // the line is set whole and starts off to the right, where its first words were
      x = (1 - eio(prog(t, seg.t - LABEL_LEAD - LABEL_SLIDE0, LABEL_SLIDE0 + LABEL_ADD))) * seg.shift;
      addOn = prog(t, seg.t - LABEL_LEAD, LABEL_ADD);
    } else if (nextGrows) {                                                 // the first words begin to move just before the rest arrives
      x = -eio(prog(t, next.t - LABEL_LEAD - LABEL_SLIDE0, LABEL_SLIDE0 + LABEL_ADD)) * next.shift;
    }
    const first = grows ? seg.base : seg.text, more = grows ? seg.add : "";
    if (labA.textContent !== first) labA.textContent = first;
    if (labB.textContent !== more) labB.textContent = more;
    labB.style.opacity = addOn;
    const el = $("label");
    el.style.opacity = a * o;
    el.style.transform = `translate(${x.toFixed(2)}px,${((1 - eo(a)) * 7).toFixed(2)}px)`;
  }

  // ------------------------------------------------------------------ one frame
  // seconds after F.end0: the «100» pops (it swells over END_RISE just before, by END_AMP of its size); from END_STILL on nothing moves
  const END_POP = 1.15, END_RISE = 0.07, END_AMP = 0.11, END_STILL = 1.7;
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
      // nothing moves after END_STILL: the last part of the card stands completely still
      $("end-logo").style.transform = `scale(${(0.95 + 0.05 * eo(prog(u, 0, 0.9)) + 0.014 * Math.min(u, END_STILL)).toFixed(4)})`;
      $("end-logo").style.opacity = prog(u, 0.08, 0.3);
      $("end-rule").style.transform = `scaleX(${eo(prog(u, 0.32, 0.5)).toFixed(3)})`;
      $("end-handle").style.opacity = prog(u, 0.55, 0.3);
      const ca2 = eo(prog(u, 0.75, 0.35));
      $("end-cta").style.opacity = ca2;
      // the line rises into place by its top, not by a CSS transform: with the transform this line came out 2/255
      // different in a few pixels depending on which frame had been drawn before it
      $("end-cta").style.top = `${(ctaTop + (1 - ca2) * 14).toFixed(2)}px`;
      if (end100) {                                           // «100» turns blue as it swells, pops once and rings out
        const v = u - END_POP;
        const rise = prog(v, -END_RISE, END_RISE);            // 0 -> 1 over the two frames before the pop
        const ring = v >= 0 ? Math.exp(-8 * v) * Math.cos(18 * v) * (1 - prog(v, END_STILL - END_POP - 0.15, 0.15)) : rise * rise;
        const k = 1 + END_AMP * ring;
        // The pop is a real change of type size about the middle of the digits, not a CSS scale: the browser keeps
        // drawn text and stretches it when only its transform changes, and then a frame depends on the one before.
        const st = end100.el.style;
        st.color = rise > 0 ? rgb(mix(INK, BLUE, rise)) : "";
        st.fontSize = `${k.toFixed(4)}em`;
        st.top = `${(0.35 * end100.em * (k - 1)).toFixed(2)}px`;
      }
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
    await init();
    seek(0);
    // water: "gl" or "svg" as the water effect reports it, "none" when no water effect is loaded
    return { duration: F.duration, fps: F.fps, water: ctx.shared.water ? ctx.shared.water.mode : "none" };
  };
  window.seek = seek;
})();
