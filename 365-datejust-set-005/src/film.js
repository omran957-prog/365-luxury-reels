/* The film's clock.  window.seek(t) draws time t (seconds); nothing depends on the previous frame.
   Every moment comes from the cues (C.<name>: when that word is said) or the scenes, so a new voice moves everything.
   The watches are layers rendered from the 3D models: shadow, ink drawing, body, seconds hand, and the bezel under
   eight positions of the studio light, which is what makes it sparkle. */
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
    ink0: -1.25, inkD: 2.6,                                  // the 41 turns from ink into metal, already under way on frame 0
    aside: C.me - 0.55,                                      // the 41 makes room
    enter: C.me - 0.22, bump: C.me + 0.20,                   // the small outline slides in and knocks it
    fill: C.dj - 0.05, fillD: Math.max(0.9, C.two + 0.35 - C.dj),
    zoom: S.s5.t0 - 0.2, glint: C.same, wide: S.s6.t0 - 0.15,
    chip: S.s5.t0 + 0.35, field: C.write - 0.1, type: C.word - 0.05, send: C.send + 0.3,
  };

  // ---------------------------------------------------------------- camera: px per mm, and the middle of the frame in mm
  // the pair stands on one line, 41.9 mm between the centres; x = 0 is half way between their outer edges
  const X41 = 17.1, X31 = -24.8;
  const CAM = [
    { t: -9, s: 16.4, x: X41 + 1.0, y: 0, d: 0.1 },
    { t: T.aside, s: 12.2, x: 0, y: 0, d: 0.75 },
    { t: T.zoom, s: 20.0, x: -2.6, y: 1.5, d: 1.0 },
    { t: T.wide, s: 12.4, x: 0, y: 4.5, d: 0.9 },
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
    for (const w of ["41", "31"]) {
      const W = window.WATCH[w], o = (IM[w] = { hw: W.hw, hh: W.hh, bz: W.bz });
      for (const k of ["body", "line", "shadow", "second"]) o[k] = await one(W[k]);
      o.bezel = await Promise.all(W.bezel.map(one));
    }
    window.WATCH = null;
    cv = $("art"); g = cv.getContext("2d"); off = document.createElement("canvas"); off.width = 1080; off.height = 1920; og = off.getContext("2d");
    for (const c of [g, og]) c.imageSmoothingQuality = "high";
  }
  // where the studio light stands (0..7, there and back): a slow drift, and a run when the bezels are named
  function light(t) {
    const x = t * 0.55 + 9 * eio(prog(t, T.glint - 0.1, 1.9)) + 2.5 * eio(prog(t, T.send, 0.8)), m = x % 14;
    return m > 7 ? 14 - m : m;
  }
  function metal(c, o, t, lag) {
    c.drawImage(o.body, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh);
    const x = light(t + lag), i = Math.min(6, Math.floor(x)), f = x - i, b = o.bz;
    c.drawImage(o.bezel[i], -b, -b, 2 * b, 2 * b);
    if (f > 0) { c.save(); c.globalAlpha *= f; c.drawImage(o.bezel[i + 1], -b, -b, 2 * b, 2 * b); c.restore(); }
    // the seconds hand steps eight times a second, as the real one does
    c.save(); c.rotate(rad(Math.floor((172 + t * 6) / 0.75) * 0.75));
    c.save(); c.globalAlpha *= 0.28; c.filter = "blur(2px) brightness(0)"; c.translate(0.25, 0.4); c.drawImage(o.second, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); c.restore();
    c.drawImage(o.second, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); c.restore();
  }
  // p = {x, y px, s px per mm, r deg};  real: 0 the ink drawing, 1 the metal, between them a sweep from the top left
  function watch(w, p, t, real, lag) {
    const o = IM[w], at = (c) => c.setTransform(p.s * Math.cos(rad(p.r)), p.s * Math.sin(rad(p.r)), -p.s * Math.sin(rad(p.r)), p.s * Math.cos(rad(p.r)), p.x, p.y);
    const m = (60 * 4 * 2 * o.hw) / (o.body.width);            // the margin round the shadow, in mm
    g.save(); at(g); g.globalAlpha = 0.25 + 0.75 * real; g.translate(0.8, 1.7); g.drawImage(o.shadow, -o.hw - m, -o.hh - m, 2 * (o.hw + m), 2 * (o.hh + m)); g.restore();
    if (real < 1) { g.save(); at(g); g.drawImage(o.line, -o.hw, -o.hh, 2 * o.hw, 2 * o.hh); g.restore(); }
    if (real <= 0) return;
    if (real >= 1) { g.save(); at(g); metal(g, o, t, lag); g.restore(); return; }
    og.setTransform(1, 0, 0, 1, 0, 0); og.globalCompositeOperation = "source-over"; og.clearRect(0, 0, 1080, 1920);
    og.save(); at(og); metal(og, o, t, lag); og.restore();
    // the sweep, in mm along the watch
    og.save(); at(og); og.globalCompositeOperation = "destination-in"; const L = 34, q = lerp(-L - 8, L + 8, real), n = 0.8;
    const gr = og.createLinearGradient(n * (q - 5), q - 5, n * (q + 5), q + 5); gr.addColorStop(0, "rgba(0,0,0,1)"); gr.addColorStop(1, "rgba(0,0,0,0)"); og.fillStyle = gr; og.fillRect(-90, -90, 180, 180); og.restore();
    g.drawImage(off, 0, 0);
  }
  // a small star of light on a flute
  function star(x, y, r, a) {
    if (a <= 0) return; g.save(); g.translate(x, y); g.globalAlpha = a; g.globalCompositeOperation = "screen";
    const h = g.createRadialGradient(0, 0, 0, 0, 0, r * 0.55); h.addColorStop(0, "rgba(255,255,255,1)"); h.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = h; g.fillRect(-r, -r, 2 * r, 2 * r);
    g.globalCompositeOperation = "source-over"; g.fillStyle = "#fff"; g.beginPath(); for (let i = 0; i < 8; i++) { const k = i % 2 ? 0.07 : 1; g.lineTo(Math.cos((i * Math.PI) / 4) * r * k, Math.sin((i * Math.PI) / 4) * r * k); } g.fill(); g.restore();
  }
  const CY = 1190;
  // a band of light crossing the glass of a watch: u runs 0..1
  function sheen(p, R, u) {
    if (u <= 0 || u >= 1) return; const r = R * p.s, x = lerp(-2.2, 2.2, u) * r;
    g.save(); g.translate(p.x, p.y); g.rotate(rad(p.r)); g.beginPath(); g.arc(0, 0, r, 0, 7); g.clip(); g.rotate(rad(24)); g.globalAlpha = Math.sin(Math.PI * u);
    const h = g.createLinearGradient(x - r * 0.5, 0, x + r * 0.5, 0); h.addColorStop(0, "rgba(255,255,255,0)"); h.addColorStop(0.45, "rgba(255,255,255,.55)"); h.addColorStop(0.6, "rgba(255,255,255,.12)"); h.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = h; g.fillRect(-3 * r, -3 * r, 6 * r, 6 * r); g.restore();
  }
  function heart(x, y, k, a) {
    if (a <= 0 || k <= 0) return; g.save(); g.translate(x, y); g.scale(k, k); g.globalAlpha = a;
    g.beginPath(); g.moveTo(0, 30); g.bezierCurveTo(-58, -8, -34, -52, 0, -22); g.bezierCurveTo(34, -52, 58, -8, 0, 30); g.closePath();
    g.fillStyle = "#F7F2EB"; g.strokeStyle = "rgb(39,72,138)"; g.lineWidth = 5; g.lineJoin = "round"; g.shadowColor = "rgba(92,78,56,.25)"; g.shadowOffsetY = 5; g.shadowBlur = 8; g.fill(); g.shadowColor = "transparent"; g.stroke();
    g.fillStyle = "rgb(39,72,138)"; g.beginPath(); g.moveTo(0, 16); g.bezierCurveTo(-34, -6, -20, -32, 0, -12); g.bezierCurveTo(20, -32, 34, -6, 0, 16); g.fill(); g.restore();
  }
  function art(t) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, 1080, 1920);
    const c = camera(t), px = (x) => 540 + (x - c.x) * c.s, py = (y) => CY + (y - c.y) * c.s;
    const say = (a) => 0.045 * Math.sin(Math.PI * prog(t, a, 0.7));     // a watch swells a little when it is named
    const k = t - T.bump, nod = ring(t - T.send, 2.2, 0.16), lean = 2.6 * eio(prog(t, T.wide + 0.2, 1.1));
    const p41 = { x: px(X41 + 2.0 * ring(k, 1.5, 0.22)), y: py(0), s: c.s * (1 + say(C.big)), r: 3.2 * ring(k, 1.5, 0.2) + 1.2 * nod - lean };
    const e = prog(t, T.enter, T.bump - T.enter), x31 = lerp(X31 - 36, X31 + 1.6, e * e) - 1.6 * eo(prog(t, T.bump, 0.35));
    const p31 = { x: px(x31), y: py(0), s: c.s * (1 + say(C.small)), r: (e < 1 ? -5 * (1 - e) : 0) - 1.8 * ring(k, 1.8, 0.25) - 1.2 * nod + lean };
    watch("41", p41, t, eio(prog(t, T.ink0, T.inkD)), 0);
    if (t > T.enter - 0.02) watch("31", p31, t, eio(prog(t, T.fill, T.fillD)), 2.3);
    // the glass catches the light when a watch turns real, and both do when the bezels are named
    const f1 = T.fill + T.fillD;
    sheen(p41, 15.2, prog(t, T.ink0 + T.inkD - 0.25, 0.9)); sheen(p31, 11.8, prog(t, f1 - 0.2, 0.8)); sheen(p41, 15.2, prog(t, T.glint + 0.25, 0.9)); sheen(p31, 11.8, prog(t, T.glint + 0.5, 0.9));
    // the knock: a few ink strokes fly from where the two cases meet
    const hit = prog(t, T.bump, 0.36);
    if (hit > 0 && hit < 1) { const hx = px(X41 - 21.5), hy = py(0); g.save(); g.strokeStyle = "rgb(21,25,20)"; g.lineWidth = 5; g.lineCap = "round"; g.globalAlpha = 1 - hit;
      for (let i = 0; i < 7; i++) { const a = rad(-90 + (i - 3) * 24 + (i % 2 ? 180 : 0)), r0 = 18 + 60 * eo(hit), r1 = r0 + 26 * (1 - hit) + 6; g.beginPath(); g.moveTo(hx + Math.cos(a) * r0 * 0.5, hy + Math.sin(a) * r0); g.lineTo(hx + Math.cos(a) * r1 * 0.5, hy + Math.sin(a) * r1); g.stroke(); } g.restore(); }
    // hers: a small heart leaves her watch when it is named
    const hu = prog(t, C.small + 0.3, 1.5); heart(p31.x + 11 * c.s, p31.y - (17 + 9 * eo(hu)) * c.s, hu > 0 ? backOut(prog(hu, 0, 0.22)) * 1.05 : 0, 1 - prog(hu, 0.72, 0.28));
    [[p41, 20.08, 16.9, -60, T.ink0 + T.inkD - 0.9 - T.glint], [p41, 20.08, 16.9, 150, T.ink0 + T.inkD - 0.3 - T.glint], [p31, 14.97, 13, -120, f1 - 0.75 - T.glint], [p31, 14.97, 13, 40, f1 - 0.3 - T.glint],
     [p41, 20.08, 16.9, -158, 0], [p31, 14.97, 13, -28, 0.12], [p41, 20.08, 16.9, 176, 0.5], [p31, 14.97, 13, 14, 0.66], [p41, 20.08, 16.9, -128, 0.95], [p31, 14.97, 13, -58, 1.05]].forEach(([p, a, b, d, l]) => {
      const u = prog(t, T.glint + l, 0.55), r = ((a + b) / 2) * p.s; star(p.x + r * Math.cos(rad(d)), p.y + r * Math.sin(rad(d)), 58 * Math.sin(Math.PI * u), Math.sin(Math.PI * u));
    });
    // ---- the two sizes
    [["dim41", p41, 41, C.big], ["dim31", p31, 31, C.small]].forEach(([id, p, mm, a]) => {
      const el = $(id), u = prog(t, a + 0.1, 0.4), o = 1 - prog(t, T.zoom - 0.05, 0.25); el.style.opacity = Math.min(prog(t, a + 0.1, 0.12), o);
      const h = (mm / 2) * c.s * eo(u), [s, l, r] = [el.children[0], el.children[1], el.children[2]]; el.style.transform = `translate(${p.x.toFixed(2)}px,${(p.y + 21.5 * c.s).toFixed(2)}px)`;
      s.style.left = `${-h}px`; s.style.width = `${2 * h}px`; l.style.left = `${-h - 1}px`; r.style.left = `${h - 2}px`;
      const v = prog(t, a + 0.22, 0.4); el.children[3].style.transform = `scale(${v > 0 ? backOut(v).toFixed(3) : 0})`;
    });
    // ---- the comment field: a quiet hint early on, then the word is written and sent
    const f = $("field"), fu = prog(t, T.field, 0.45), big = lerp(0.62, 1, fu > 0 ? backOut(fu) : 0), away = prog(t, T.chip, 0.35);
    f.style.opacity = eo(away); f.style.transform = `translateY(${((1 - eo(away)) * 30 + (1 - clamp(big)) * 170).toFixed(2)}px) scale(${big.toFixed(4)})`;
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
