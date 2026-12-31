/* The film's clock.  window.seek(t) draws time t (seconds); nothing depends on the previous frame.
   Every moment comes from the cues (C.<name>: when that word is said) or the scenes, so a new voice moves everything.
   The watches are layers rendered from the 3D models: shadow, ink drawing, the watch in metal (its bracelet fading out), seconds hand. */
(function () {
  "use strict";
  const F = window.FILM, C = F.cues, $ = (id) => document.getElementById(id), S = {};
  F.scenes.forEach((s) => (S[s.id] = s));
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, u) => a + (b - a) * u, prog = (t, a, d) => clamp((t - a) / d);
  const eio = (u) => (u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2), eo = (u) => 1 - Math.pow(1 - u, 3), rad = (d) => (d * Math.PI) / 180;
  const backOut = (u) => 1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2);
  const ring = (x, f, z) => (x > 0 ? Math.exp(-z * 2 * Math.PI * f * x) * Math.sin(2 * Math.PI * f * x) : 0);
  const INK = [21, 25, 20], GREEN = [50, 80, 70], BLUE = [39, 72, 138], GREY = [105, 101, 94];
  const mix = (a, b, u) => a.map((v, i) => lerp(v, b[i], u)), rgb = (c) => `rgb(${c.map((v) => v | 0).join(",")})`;

  // ---------------------------------------------------------------- moments
  const T = {
    ink0: -1.25, inkD: 2.6,                                  // the first watch turns from ink into metal, already under way on frame 0
    stamp: C.out + 0.28, price: C.price + 0.1,
    back: S.s2.t0 - 0.25, line: C.who + 0.25, verdict: C.after + 0.35,
    tags: C.not + 0.15, down: C.rise - 0.05,
    aside: S.s4.t0 - 0.3, enter: S.s4.t0 - 0.05, fill: C.sd - 0.1, fillD: 1.1, sixty: C.sixty + 0.2,
    wide: S.s5.t0 - 0.15, note: C.only + 0.1, field: C.you + 0.6, type: C.write + 0.2,
  };
  T.send = T.type + F.keyword.length * 0.11 + 0.35;

  // ---------------------------------------------------------------- camera: px per mm, and the middle of the frame in mm
  const XG = 24.2, XS = -24.2;                               // where the two stand once the second has come in
  const CAM = [
    { t: -9, s: 16.4, x: 1.0, y: 0, d: 0.1 },
    { t: T.back, s: 13.2, x: 1.0, y: 5.5, d: 0.8 },
    { t: T.aside, s: 10.4, x: 1.2, y: 1.0, d: 0.8 },
    { t: T.wide, s: 10.4, x: 1.2, y: 6.5, d: 0.9 },
  ];
  function camera(t) {
    let c = { ...CAM[0] };
    for (const k of CAM.slice(1)) { const u = eio(prog(t, k.t, k.d)); c = { s: Math.exp(lerp(Math.log(c.s), Math.log(k.s), u)), x: lerp(c.x, k.x, u), y: lerp(c.y, k.y, u) }; }
    c.s *= 1 + 0.03 * Math.sin((t / F.end0) * Math.PI * 3 + 0.4);      // nothing ever stands still
    return c;
  }

  // ---------------------------------------------------------------- the watches
  const IM = {}; let cv, g, off, og;
  async function load() {
    const one = async (src) => { const im = new Image(); im.src = src; await im.decode(); return createImageBitmap(im); };
    for (const w of ["gmt", "op"]) {
      const W = window.WATCH[w], o = (IM[w] = { hw: W.hw, hh: W.hh, r: W.r });
      for (const k of ["body", "line", "shadow", "second"]) o[k] = await one(W[k]);
    }
    window.WATCH = null;
    cv = $("art"); g = cv.getContext("2d"); off = document.createElement("canvas"); off.width = 1080; off.height = 1920; og = off.getContext("2d");
    for (const c of [g, og]) c.imageSmoothingQuality = "high";
  }
  function metal(c, o, t, lag) {
    c.drawImage(o.body, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh);
    // the seconds hand steps eight times a second, as the real one does
    c.save(); c.rotate(rad(Math.floor((172 + (t + lag) * 6) / 0.75) * 0.75));
    c.save(); c.globalAlpha *= 0.3; c.filter = "blur(2px) brightness(0)"; c.translate(0.25, 0.4); c.drawImage(o.second, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); c.restore();
    c.drawImage(o.second, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); c.restore();
  }
  // p = {x, y px, s px per mm, r deg};  real: 0 the ink drawing, 1 the bezel and dial as they are, between them a sweep from the top left
  function watch(w, p, t, real, lag) {
    const o = IM[w], at = (c) => c.setTransform(p.s * Math.cos(rad(p.r)), p.s * Math.sin(rad(p.r)), -p.s * Math.sin(rad(p.r)), p.s * Math.cos(rad(p.r)), p.x, p.y);
    const m = (60 * 4 * 2 * o.hw) / (o.body.width);            // the margin round the shadow, in mm
    g.save(); at(g); g.translate(0.6, 1.4); g.drawImage(o.shadow, -o.hw - m, -o.hh - m, 2 * (o.hw + m), 2 * (o.hh + m)); g.restore();
    g.save(); at(g); g.drawImage(o.line, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); g.restore();   // the drawing lies under the metal
    if (real <= 0) return;
    if (real >= 1) { g.save(); at(g); metal(g, o, t, lag); g.restore(); return; }
    og.setTransform(1, 0, 0, 1, 0, 0); og.globalCompositeOperation = "source-over"; og.clearRect(0, 0, 1080, 1920);
    og.save(); at(og); metal(og, o, t, lag); og.restore();
    og.save(); at(og); og.globalCompositeOperation = "destination-in"; const L = 40, q = lerp(-L - 8, L + 8, real), n = 0.8;
    const gr = og.createLinearGradient(n * (q - 5), q - 5, n * (q + 5), q + 5); gr.addColorStop(0, "rgba(0,0,0,1)"); gr.addColorStop(1, "rgba(0,0,0,0)"); og.fillStyle = gr; og.fillRect(-90, -90, 180, 180); og.restore();
    g.drawImage(off, 0, 0);
  }
  // a small star of light
  function star(x, y, r, a) {
    if (a <= 0) return; g.save(); g.translate(x, y); g.globalAlpha = a; g.globalCompositeOperation = "screen";
    const h = g.createRadialGradient(0, 0, 0, 0, 0, r * 0.55); h.addColorStop(0, "rgba(255,255,255,1)"); h.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = h; g.fillRect(-r, -r, 2 * r, 2 * r);
    g.globalCompositeOperation = "source-over"; g.fillStyle = "#fff"; g.beginPath(); for (let i = 0; i < 8; i++) { const k = i % 2 ? 0.07 : 1; g.lineTo(Math.cos((i * Math.PI) / 4) * r * k, Math.sin((i * Math.PI) / 4) * r * k); } g.fill(); g.restore();
  }
  const CY = 1190;
  // a band of light crossing a watch: u runs 0..1
  function sheen(p, R, u) {
    if (u <= 0 || u >= 1) return; const r = R * p.s, x = lerp(-2.2, 2.2, u) * r;
    g.save(); g.translate(p.x, p.y); g.rotate(rad(p.r)); g.beginPath(); g.arc(0, 0, r, 0, 7); g.clip(); g.rotate(rad(24)); g.globalAlpha = Math.sin(Math.PI * u);
    const h = g.createLinearGradient(x - r * 0.5, 0, x + r * 0.5, 0); h.addColorStop(0, "rgba(255,255,255,0)"); h.addColorStop(0.45, "rgba(255,255,255,.42)"); h.addColorStop(0.6, "rgba(255,255,255,.10)"); h.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = h; g.fillRect(-3 * r, -3 * r, 6 * r, 6 * r); g.restore();
  }
  // a card, a stamp or a tag: it pops in at a, leaves at b
  function chip(t, id, x, y, a, b, r = 0, k = 1, slam = false) {
    const el = $(id), u = prog(t, a, slam ? 0.22 : 0.34), o = 1 - prog(t, b, 0.22); el.style.opacity = Math.min(prog(t, a, 0.08), o).toFixed(3);
    const sc = (slam ? lerp(1.9, 1, eo(u)) * (1 + 0.06 * ring(t - a - 0.22, 5, 0.3)) : u > 0 ? backOut(u) : 0) * k;
    el.style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px) translate(-50%,-50%) rotate(${r}deg) scale(${sc.toFixed(4)})`;
  }
  function art(t) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, 1080, 1920);
    const c = camera(t), px = (x) => 540 + (x - c.x) * c.s, py = (y) => CY + (y - c.y) * c.s, far = 99;
    const say = (a) => 0.04 * Math.sin(Math.PI * prog(t, a, 0.7));      // a watch swells a little when it is named
    const hit = ring(t - T.stamp - 0.2, 2.4, 0.3), nod = ring(t - T.send, 2.2, 0.16), lean = 2.2 * eio(prog(t, T.wide + 0.2, 1.1));
    const pg = { x: px(lerp(0, XG, eio(prog(t, T.aside, 0.8)))), y: py(0) + 5 * hit, s: c.s * (1 + say(C.out) + say(C.want - 0.2)), r: 1.6 * hit + 1.0 * nod - lean };
    const e = eo(prog(t, T.enter, 0.75)), ps = { x: px(lerp(XS - 60, XS, e)), y: py(0), s: c.s * (1 + say(C.sd)), r: -6 * (1 - e) - 1.0 * nod + lean };
    watch("gmt", pg, t, eio(prog(t, T.ink0, T.inkD)), 0);
    if (t > T.enter - 0.02) watch("op", ps, t, eio(prog(t, T.fill, T.fillD)), 2.3);
    const f1 = T.fill + T.fillD;
    sheen(pg, 20, prog(t, T.ink0 + T.inkD - 0.25, 0.9)); sheen(pg, 20, prog(t, T.price + 0.2, 0.9)); sheen(pg, 20, prog(t, C.want - 0.25, 1.1)); sheen(ps, 20, prog(t, f1 - 0.2, 0.8)); sheen(pg, 20, prog(t, T.note + 0.3, 0.9)); sheen(ps, 20, prog(t, T.note + 0.55, 0.9));
    [[pg, 17, -52, T.ink0 + T.inkD - 0.5], [pg, 17, 138, T.price + 0.55], [ps, 18, -118, f1 - 0.25], [ps, 18, 40, T.sixty + 0.2]].forEach(([p, r, d, a]) => {
      const u = prog(t, a, 0.55); star(p.x + r * p.s * Math.cos(rad(d)), p.y + r * p.s * Math.sin(rad(d)), 54 * Math.sin(Math.PI * u), Math.sin(Math.PI * u));
    });
    const k = c.s / 16.4;
    // ---- the first watch: out of the catalogue, and what it asks today
    chip(t, "stamp", pg.x - 11 * pg.s, pg.y + 25.5 * pg.s, T.stamp, far, -9, lerp(1, 0.82, prog(t, T.aside, 0.8)), true);
    chip(t, "price", 540, 1655, T.price, T.back - 0.1);
    // ---- before the news, after the news
    chip(t, "tl", 540, 1668, T.line, S.s3.t0 - 0.2); $("tl").classList.toggle("done", t >= T.verdict);
    // ---- wanted, not wanted
    chip(t, "up", 300, 1600, T.tags, T.aside - 0.15, -3); chip(t, "down", 780, 1690, T.down, T.aside - 0.15, 3);
    // ---- the second watch: what the forums expect
    chip(t, "pred", ps.x - 9 * ps.s, ps.y + 27 * ps.s, T.fill + 0.75, far, -9, 0.82, true);
    chip(t, "sixty", ps.x + 11 * ps.s, ps.y + 39 * ps.s, T.sixty, T.wide - 0.1);
    // ---- the comment field: a guess is written and sent
    const f = $("field"), fu = prog(t, T.field, 0.45), big = lerp(0.62, 1, fu > 0 ? backOut(fu) : 0);
    f.style.opacity = prog(t, T.field, 0.12); f.style.transform = `translateY(${((1 - clamp(big)) * 170 + 60).toFixed(2)}px) scale(${big.toFixed(4)})`;
    const n = Math.floor(clamp((t - T.type) / 0.11 + 1, 0, F.keyword.length)), typed = t >= T.type;
    $("f-hint").style.opacity = typed ? 0 : 1; $("f-word").textContent = typed ? F.keyword.slice(0, n) : "";
    $("f-send").style.transform = `scale(${(1 - 0.16 * Math.sin(Math.PI * prog(t, T.send, 0.3))).toFixed(3)})`;
  }

  // ---------------------------------------------------------------- captions and label
  let words = [];
  function captions(t) {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      const el = ph._el, hook = ph._w[0] === words[0];
      if ((t < ph.t0 - 0.08 && !hook) || t >= ph.t1) { el.style.opacity = 0; el.style.display = "none"; return; }
      const out = prog(t, ph.t1 - 0.2, 0.14); el.style.display = ""; el.style.opacity = 1 - out;
      ph._w.forEach((w, i) => {
        const a = eo(prog(t, w.t - 0.06, 0.24)), next = i + 1 < ph._w.length ? ph._w[i + 1].t : w.t + 0.62, v = hook ? 1 : a, st = w._el.style;
        let col = w.col === "b" ? BLUE : mix(GREEN, INK, prog(t, next - 0.04, 0.18)); if (hook) col = mix(GREY, col, i === 0 ? 1 : a);
        st.opacity = v; st.filter = v < 0.995 ? `blur(${((1 - v) * 13).toFixed(2)}px)` : "none"; st.transform = `translateY(${((1 - v) * 9).toFixed(2)}px)`; st.color = rgb(mix(col, GREY, out));
      });
    }));
    let j = 0; F.scenes.forEach((s, i) => { if (t >= s.t0 - 0.02) j = i; });
    const a = j ? prog(t, F.scenes[j].t0 - 0.02, 0.24) : 1, nx = F.scenes[j + 1], l = $("label");
    if (l.textContent !== F.scenes[j].label) l.textContent = F.scenes[j].label;
    l.style.opacity = a * (nx ? 1 - prog(t, nx.t0 - 0.14, 0.12) : 1);
  }
  window.seek = function (t) {
    art(t); captions(t);
    const e = prog(t, F.end0, 0.32), u = t - F.end0; $("end").style.opacity = e; if (!e) return;
    $("end-logo").style.transform = `scale(${(0.95 + 0.05 * eo(prog(u, 0, 0.9))).toFixed(4)})`; $("end-logo").style.opacity = prog(u, 0.08, 0.3);
    $("end-rule").style.transform = `scaleX(${eo(prog(u, 0.25, 0.4)).toFixed(3)})`; $("end-handle").style.opacity = prog(u, 0.4, 0.3); $("end-cta").style.opacity = eo(prog(u, 0.5, 0.3));
  };
  window.initFilm = async function () {
    await Promise.all(['700 89px "Rubik"', '700 20px "JetBrains Mono"'].map((f) => Promise.all([document.fonts.load(f, "ساعة"), document.fonts.load(f, "A 41")]))); await document.fonts.ready;
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      ph._el = $(ph.id); ph._w = [].concat(...ph.lines); ph._w.forEach((w) => { w._el = $(w.id); }); let m = 0;
      ph._el.querySelectorAll(".ln").forEach((ln) => { const b = [...ln.querySelectorAll(".w")].map((s) => s.getBoundingClientRect()); m = Math.max(m, Math.max(...b.map((r) => r.right)) - Math.min(...b.map((r) => r.left))); });
      const k = Math.min(1, 950 / m); if (k < 1) ph._el.style.fontSize = (ph._el.classList.contains("big") ? 200 : 89) * k + "px"; words = words.concat(ph._w);
    }));
    $("end-paper").src = $("paper").src; $("end-logo").src = $("logo").src;
    await Promise.all([...document.images].map((im) => im.decode())); await load(); window.seek(0);
    return { duration: F.duration, fps: F.fps };
  };
})();
