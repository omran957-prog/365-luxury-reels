/* The film's clock.  window.seek(t) places every element for time t (seconds);
   nothing here depends on the previous frame, so any frame can be drawn alone.
   window.FILM (the timeline) is written into the page by build_page.py. */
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

  const INK = [21, 25, 20], GREEN = [50, 80, 70], BLUE = [39, 72, 138], GREY = [150, 146, 136];
  const mix = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
  const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;

  // ------------------------------------------------------------------ the watch on the page
  // centre x, centre y, pixels per unit (the dial's radius is 15 units), tilt in degrees
  const POSE = {
    s1: [520, 1140, 19.6, 0],                                // the whole watch
    s2: [430, 1130, 25.0, 0],                                // pushers and crown in view
    s3: [520, 1010, 30.0, 0],                                // the bottom circle
    s4: [430, 1130, 25.0, 0],                                // pusher at 2 and the centre hand
    s5: [520, 1110, 29.0, 0],                                // the two upper circles
    s6: [520, 1170, 31.0, 0],                                // the bezel
    s7: [500, 1150, 19.0, -7],
    s8: [500, 1150, 19.0, -7],
  };
  function poseOf(i, t) {
    const sc = F.scenes[i], p = POSE[sc.id];
    const u = (t - sc.t0) / (sc.t1 - sc.t0);                 // a slow push-in: nothing ever stands still
    return [p[0], p[1], p[2] * (1 + 0.02 * u), p[3]];
  }
  function watchPose(t) {
    let j = 0;
    for (let i = 0; i < F.scenes.length; i++) if (t >= F.scenes[i].t0 - 0.1) j = i;
    const cur = poseOf(j, t);
    if (j === 0) return cur;
    const w = eio(prog(t, F.scenes[j].t0 - 0.1, 0.7));
    if (w >= 1) return cur;
    const prev = poseOf(j - 1, t);
    return cur.map((v, k) => lerp(prev[k], v, w));
  }

  // ------------------------------------------------------------------ small helpers for the art
  const pops = {};
  function pop(id, t, tin, tout) {
    const el = pops[id] || (pops[id] = $(id));
    if (!el) return 0;
    const a = prog(t, tin, 0.16) * (1 - prog(t, tout - 0.18, 0.18));
    if (a <= 0) { el.setAttribute("opacity", 0); return 0; }
    const k = 0.84 + 0.16 * back(prog(t, tin, 0.32));
    el.setAttribute("opacity", n2(a));
    el.setAttribute("transform", `translate(${el.dataset.cx},${el.dataset.cy}) scale(${n2(k)})`);
    return a;
  }
  const ring = (id, a, t) => {                                // a blue ring that breathes a little
    const el = $(id);
    el.setAttribute("opacity", n2(a * (0.8 + 0.2 * Math.sin(t * 6.5))));
  };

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
      if (k < 1) ph._el.style.fontSize = 89 * k + "px";
      words = words.concat(ph._w);
    }));
    $("end-paper").src = $("paper").src;
    $("end-logo").src = $("logo").src;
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
    const pose = watchPose(t);
    $("watch").setAttribute("transform", `translate(${n2(pose[0])},${n2(pose[1])}) rotate(${n2(pose[3])}) scale(${pose[2].toFixed(4)})`);
    const end = S.s8.t0;

    // ---- the hands: 10:10 and the centre hand at 12 while the watch is shown whole; lifted off while the dial is read
    const handsA = 1 - win(t, S.s2.t0 + 0.05, S.s7.t0 + 0.4, 0.4, 0.4);
    $("w-hands").setAttribute("opacity", n2(handsA));
    $("w-hand-hour").setAttribute("transform", "rotate(305.3)");
    $("w-hand-min").setAttribute("transform", `rotate(${n2(60 + t * 0.1)})`);

    // ---- the centre hand: waits at 12, starts at the press, runs through scene 4, then rests
    const tp = C.press + 0.28, tEnd = S.s4.t1 - 0.2;
    const run = clamp((t - tp) / (tEnd - tp), 0, 1);
    const chrono = t < tp || t > S.s6.t0 ? 0 : run * 480;                // degrees: a turn and a third, sped up, then reset
    const chronoA = prog(t, S.s4.t0 - 0.1, 0.3) * (1 - 0.7 * prog(t, S.s5.t0, 0.4)) * (1 - prog(t, S.s6.t0, 0.3));
    const ch = $("w-hand-chrono");
    ch.setAttribute("transform", `rotate(${n2(chrono % 360)})`);
    ch.setAttribute("opacity", n2(Math.max(chronoA, handsA > 0.5 ? handsA : chronoA)));

    // ---- the small seconds: the only circle that never stops (real speed)
    $("w-sub-sec").setAttribute("transform", `rotate(${n2((t * 6 + 24) % 360)})`);
    // ---- the counters: one full turn each, shown in scene 5
    const pr = eio(prog(t, C.right + 0.15, Math.max(0.6, C.left - C.right - 0.15)));
    const pl = eio(prog(t, C.left + 0.15, Math.max(0.6, S.s5.t1 - C.left - 0.5)));
    $("w-sub-min").setAttribute("transform", `rotate(${n2(360 * pr)})`);
    $("w-sub-hr").setAttribute("transform", `rotate(${n2(360 * pl)})`);

    // ---- the pusher at 2 goes in when it is pressed
    const press = Math.sin(Math.PI * prog(t, C.press, 0.32)) ** 0.7;
    $("w-push-top").setAttribute("transform", `translate(${n2(-0.85 * press)},0)`);

    // ---- blue rings on what the sentence is about
    ring("w-hi-sec", win(t, C.one - 0.1, S.s1.t1 + 0.1, 0.25, 0.3) * (1 - prog(t, S.s1.t1, 0.01)) + win(t, S.s3.t0, S.s3.t1, 0.25, 0.3), t);
    ring("w-hi-hr", win(t, C.three - 0.1, C.one - 0.05, 0.25, 0.15) + 0.0 + win(t, C.left - 0.05, S.s5.t1 + 0.1, 0.2, 0.3), t);
    ring("w-hi-min", win(t, C.three - 0.1, C.one - 0.05, 0.25, 0.15) + win(t, C.right - 0.05, C.left + 0.2, 0.2, 0.3), t);
    ring("w-hi-push-top", win(t, S.s2.t0 + 0.3, S.s2.t1, 0.25, 0.3) + win(t, S.s4.t0 + 0.1, C.press + 0.7, 0.2, 0.3), t);
    ring("w-hi-push-bot", win(t, S.s2.t0 + 0.5, S.s2.t1, 0.25, 0.3), t);
    $("w-bezel-hi").setAttribute("opacity", n2(win(t, C.bezel - 0.05, S.s6.t1, 0.25, 0.3)));

    // ---- the boxes at the foot of the picture
    F.scenes.forEach((sc) => { if ($("bx-" + sc.id)) pop("bx-" + sc.id, t, sc.t0 + 0.5, sc.id === "s8" ? F.end0 + 1 : sc.t1 - 0.05); });

    // ---- scene 7: the watch again, with its name on a tag
    const tg = $("tag"), tt = t - (S.s7.t0 + 0.35);
    if (tt <= 0 || t > S.s8.t1 + 1) tg.setAttribute("opacity", 0);
    else {
      const swing = 2.5 + 11 * Math.exp(-1.5 * tt) * Math.cos(5.4 * tt);
      tg.setAttribute("opacity", n2(prog(tt, 0, 0.18)));
      tg.setAttribute("transform", `translate(872,${n2(800 - 46 * (1 - eo(prog(tt, 0, 0.4))))}) rotate(${n2(swing)},0,-150)`);
    }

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
