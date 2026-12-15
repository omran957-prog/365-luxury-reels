/* The film's clock.  window.seek(t) places every element for time t (seconds);
   nothing here depends on the previous frame, so any frame can be drawn alone.
   window.FILM (the timeline) is written into the page by build_page.py. */
(function () {
  "use strict";
  const F = window.FILM, C = F.cues, N = F.count;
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
    s1: [520, 1140, 19.6, 0],                                // the whole watch, the dial already readable
    s2: [520, 1120, 28.9, 0], s3: [520, 1120, 29.3, 0],      // the dial fills the frame: this is where people pause
    s4: [520, 1120, 29.0, 0], s5: [520, 1120, 29.0, 0],
    s6: [520, 1190, 32.5, 0],                                // towards the crown
    s7: [520, 1120, 28.6, 0],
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
    const w = eio(prog(t, F.scenes[j].t0 - 0.1, j === 1 || j === F.scenes.length - 1 ? 0.8 : 0.55));
    if (w >= 1) return cur;
    const prev = poseOf(j - 1, t);
    return cur.map((v, k) => lerp(prev[k], v, w));
  }
  function toScreen(p, xy) {
    const a = rad(p[3]), c = Math.cos(a), s = Math.sin(a);
    return [p[0] + p[2] * (xy[0] * c - xy[1] * s), p[1] + p[2] * (xy[0] * s + xy[1] * c)];
  }

  // ------------------------------------------------------------------ small helpers for the art
  const pops = {};
  function pop(id, t, tin, tout) {
    const el = pops[id] || (pops[id] = $(id));
    const a = prog(t, tin, 0.16) * (1 - prog(t, tout - 0.18, 0.18));
    if (a <= 0) { el.setAttribute("opacity", 0); return 0; }
    const k = 0.84 + 0.16 * back(prog(t, tin, 0.32));
    el.setAttribute("opacity", n2(a));
    el.setAttribute("transform", `translate(${el.dataset.cx},${el.dataset.cy}) scale(${n2(k)})`);
    return a;
  }
  function elbow(id, from, to, p, a) {
    const g = $(id);
    g.setAttribute("opacity", n2(a));
    if (a <= 0) return;
    const L = Math.abs(to[1] - from[1]) + Math.abs(to[0] - from[0]);
    const d = `M${n2(from[0])},${n2(from[1])} L${n2(from[0])},${n2(to[1])} L${n2(to[0])},${n2(to[1])}`;
    for (const k of ["-h", "-p"]) {
      const e = $(id + k);
      e.setAttribute("d", d);
      e.setAttribute("stroke-dasharray", n2(L));
      e.setAttribute("stroke-dashoffset", n2(L * (1 - p)));
    }
    const dot = $(id + "-d");
    dot.setAttribute("cx", n2(to[0])); dot.setAttribute("cy", n2(to[1]));
    dot.setAttribute("opacity", n2(prog(p, 0.9, 0.1)));
  }

  // ------------------------------------------------------------------ when each word is counted
  // The words light up one after another between the cue that names the direction and the number being said.
  function steps(from, to, n) {
    const t0 = from + 0.22;
    const step = clamp((to + 0.1 - t0) / n, 0.085, 0.2);
    return Array.from({ length: n }, (_, k) => t0 + k * step);
  }
  const TA = steps(C.across, C.ten, N.across), TD = steps(C.down, C.ten2, N.down);
  const counted = (T, t) => T.filter((x) => t >= x).length;

  // ------------------------------------------------------------------ captions and the label
  let words = [];
  function init() {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      ph._el = $(ph.id);
      ph._w = [].concat(...ph.lines);
      ph._w.forEach((w) => { w._el = $(w.id); });
      let wmax = 0;                                           // long lines are set smaller, as in the reference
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
    const arc = $("count-arc");
    init.arcLen = 2 * Math.PI * parseFloat(arc.getAttribute("r"));
    arc.setAttribute("stroke-dasharray", n2(init.arcLen));
  }

  function captions(t) {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      const el = ph._el;
      if ((t < ph.t0 - 0.08 && ph._w[0] !== words[0]) || t >= ph.t1) { el.style.opacity = 0; return; }
      const out = prog(t, ph.t1 - (ph.big ? 0.14 : 0.25), ph.big ? 0.1 : 0.16);
      el.style.opacity = 1 - out;
      const ws = ph._w;
      // the opening question is whole on the first frame, in grey; each word takes its colour when it is spoken.
      // Someone scrolling reads the question before the voice reaches its end (insights: most leave in 3 s).
      const hook = ws[0] === words[0];
      for (let i = 0; i < ws.length; i++) {
        const w = ws[i];
        const a = eo(prog(t, w.t - 0.06, 0.24));
        const next = i + 1 < ws.length ? ws[i + 1].t : w.t + 0.62;
        const k = prog(t, next - 0.04, 0.18);                 // the newest word is green, then it settles
        let col = w.col === "b" || ph.big ? BLUE : mix(GREEN, INK, k);
        if (hook) col = mix(GREY, col, w === words[0] ? 1 : a);
        col = mix(col, GREY, out);
        const st = w._el.style;
        const v = hook ? 1 : a;
        st.opacity = v;
        st.filter = v < 0.995 ? `blur(${((1 - v) * 13).toFixed(2)}px)` : "none";
        st.transform = ph.big ? `scale(${(1.28 - 0.28 * v).toFixed(3)})` : `translateY(${((1 - v) * 9).toFixed(2)}px)`;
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

    // ---- the hands: 10:10 while the watch is shown, lifted off while the dial is being read
    const handsA = 1 - win(t, S.s2.t0 + 0.05, S.s8.t0 + 0.55, 0.4, 0.4);
    $("w-hands").setAttribute("opacity", n2(handsA));
    $("w-hand-hour").setAttribute("transform", "rotate(305.3)");
    $("w-hand-min").setAttribute("transform", `rotate(${n2(63 + t * 0.1)})`);
    $("w-hand-sec").setAttribute("transform", `rotate(${n2((186 + 6 * t) % 360)})`);

    // ---- scene 1: the question
    pop("bx-q", t, C.word + 0.1, S.s1.t1 - 0.1);

    // ---- scene 3: the time that is left, as a ring that empties
    const ca = win(t, S.s3.t0 - 0.05, S.s3.t1 + 0.1, 0.2, 0.2);
    $("count-arc").setAttribute("opacity", n2(0.95 * ca));
    if (ca > 0) $("count-arc").setAttribute("stroke-dashoffset", n2(-init.arcLen * prog(t, S.s3.t0, S.s3.t1 - S.s3.t0)));

    // ---- scenes 4 to 7: the count
    const end = S.s8.t0 - 0.12;
    const all = prog(t, C.total, 0.3);                        // every counted word at once
    const veil = 0.74 * prog(t, C.across - 0.02, 0.28) * (1 - 0.3 * all) * (1 - prog(t, end, 0.3));
    $("w-veil").setAttribute("opacity", n2(veil));
    const show = (id, k, T, hideAt) => {
      const el = $(id + k);
      const first = eo(prog(t, T[k], 0.13)) * (1 - prog(t, hideAt - 0.12, 0.24));
      const again = eo(prog(t, C.total + 0.025 * k, 0.2));
      const a = Math.max(first, again) * (1 - prog(t, end, 0.25));
      el.setAttribute("opacity", n2(a));
      const b = $(id.replace("wd-", "wb-") + k);
      b.setAttribute("opacity", n2(a * (1 - again)));            // the numbers belong to one direction at a time
      if (a > 0) b.setAttribute("transform", `${b.dataset.at} scale(${n2(0.4 + 0.6 * back(prog(t, T[k], 0.28)))})`);
    };
    for (let k = 0; k < N.across; k++) show("wd-a", k, TA, C.down);
    for (let k = 0; k < N.down; k++) show("wd-d", k, TD, C.crown);
    pop("bx-across", t, C.across, end);
    pop("bx-down", t, C.down, end);
    $("bx-across-v").textContent = String(counted(TA, t));
    $("bx-down-v").textContent = String(counted(TD, t));

    // the name printed under the crown
    const na = win(t, C.under - 0.05, end + 0.2, 0.18, 0.22);
    $("w-name-hi").setAttribute("opacity", n2(na));
    const pu = (t - C.under) / 0.75, pg = $("ping");
    if (pu >= 0 && pu < 1) {
      pg.setAttribute("opacity", n2((1 - pu) * (1 - pu)));
      pg.setAttribute("rx", n2(lerp(3.6, 7.2, eo(pu)))); pg.setAttribute("ry", n2(lerp(1.2, 3.4, eo(pu))));
    } else pg.setAttribute("opacity", 0);
    const ba = pop("bx-name", t, C.crown + 0.1, end);
    elbow("lead-name", [176, 722], toScreen(pose, [-3.6, F.unit.name_y]), eo(prog(t, C.under, 0.34)), ba * prog(t, C.under - 0.04, 0.08));
    pop("bx-total", t, C.total + 0.08, end);
    $("bx-total-v").textContent = t < C.n21 ? "10+10+1" : String(N.total);

    // ---- scene 8: the watch again, with its name on a tag
    const tg = $("tag"), tt = t - (S.s8.t0 + 0.45);
    if (tt <= 0) tg.setAttribute("opacity", 0);
    else {
      const swing = 2.5 + 11 * Math.exp(-1.5 * tt) * Math.cos(5.4 * tt);
      tg.setAttribute("opacity", n2(prog(tt, 0, 0.18)));
      tg.setAttribute("transform", `translate(872,${n2(800 - 46 * (1 - eo(prog(tt, 0, 0.4))))}) rotate(${n2(swing)},0,-150)`);
    }
    pop("bx-stock", t, C.avail, F.end0 + 1);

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
