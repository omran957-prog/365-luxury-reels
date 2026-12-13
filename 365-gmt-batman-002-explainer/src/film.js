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
  const sine = (u) => 0.5 - 0.5 * Math.cos(Math.PI * u);
  const eo = (u) => 1 - Math.pow(1 - u, 3);
  const back = (u) => 1 + 2.70158 * Math.pow(u - 1, 3) + 1.70158 * Math.pow(u - 1, 2);
  const win = (t, a, b, fin = 0.2, fout = 0.2) => prog(t, a, fin) * (1 - prog(t, b - fout, fout));
  const rad = (d) => (d * Math.PI) / 180;
  const pol = (r, deg) => [r * Math.sin(rad(deg)), -r * Math.cos(rad(deg))];
  const n2 = (v) => (Math.round(v * 100) / 100).toString();

  const INK = [21, 25, 20], GREEN = [50, 80, 70], BLUE = [39, 72, 138], GREY = [150, 146, 136];
  const mix = (a, b, u) => [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
  const rgb = (c) => `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`;

  // ------------------------------------------------------------------ the watch on the page
  // centre x, centre y, pixels per millimetre, tilt in degrees
  const POSE = {
    // (the watch sits left of centre, as in the reference: the right edge belongs to Instagram's buttons)
    s1: [470, 1170, 11.3, 0], s2: [470, 1480, 5.2, 0], s3: [470, 1170, 10.9, 0],
    s4: [470, 1170, 11.2, 0], s5: [470, 1170, 11.45, 0], s6: [500, 1235, 10.2, -9],
  };
  function poseOf(i, t) {
    const sc = F.scenes[i], p = POSE[sc.id];
    const u = (t - sc.t0) / (sc.t1 - sc.t0);                 // a slow push-in: nothing ever stands still
    return [p[0], p[1], p[2] * (1 + 0.022 * u), p[3]];
  }
  function watchPose(t) {
    let j = 0;
    for (let i = 0; i < F.scenes.length; i++) if (t >= F.scenes[i].t0 - 0.1) j = i;
    const cur = poseOf(j, t);
    if (j === 0) return cur;
    const w = eio(prog(t, F.scenes[j].t0 - 0.1, 0.62));
    if (w >= 1) return cur;
    const prev = poseOf(j - 1, t);
    return cur.map((v, k) => lerp(prev[k], v, w));
  }
  function toScreen(p, xy) {
    const a = rad(p[3]), c = Math.cos(a), s = Math.sin(a);
    return [p[0] + p[2] * (xy[0] * c - xy[1] * s), p[1] + p[2] * (xy[0] * s + xy[1] * c)];
  }

  // ------------------------------------------------------------------ the time it shows
  // Moscow, 22:10 on the dial; New York, 15:10 on the 24-hour hand.
  const H0 = 305, M0 = 60, G0 = 227.5;
  const LAP0 = C.turn - 0.05, LAP1 = C.point - 0.22;
  function hands(t) {
    const p = sine(prog(t, LAP0, LAP1 - LAP0));
    const dH = 24 * p;                                        // one day passes
    return { dH, p, hour: H0 + dH * 30, min: M0 + dH * 360 + t * 0.1, gmt: G0 + dH * 15, sec: 100 + 6 * t };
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
  function ring(id, events, t) {
    const el = $(id);
    let a = 0;
    for (const e of events) {
      const u = (t - e.t) / (e.d || 0.7);
      if (u >= 0 && u < 1) {
        const xy = e.at();
        el.setAttribute("cx", n2(xy[0])); el.setAttribute("cy", n2(xy[1]));
        el.setAttribute("r", n2(lerp(e.r0 || 1.2, e.r1 || 5.2, eo(u))));
        a = (1 - u) * (1 - u) * 0.95;
      }
    }
    el.setAttribute("opacity", n2(a));
  }
  function arc(r, a0, a1) {
    if (a1 - a0 < 0.5) return "";
    const pts = [];
    const n = Math.max(2, Math.ceil((a1 - a0) / 3));
    for (let i = 0; i <= n; i++) { const p = pol(r, lerp(a0, a1, i / n)); pts.push(n2(p[0]) + "," + n2(p[1])); }
    return "M" + pts.join(" L");
  }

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
    const route = $("route");
    init.route = route; init.routeLen = route.getTotalLength();
    init.zoneX = [0, 1, 2, 3, 4, 5, 6].map((i) => 150 + (i + 0.5) * (930 - 150) / 7);
  }

  function captions(t) {
    F.scenes.forEach((sc) => sc.phrases.forEach((ph) => {
      const el = ph._el;
      if ((t < ph.t0 - 0.08 && ph._w[0] !== words[0]) || t >= ph.t1) { el.style.opacity = 0; return; }
      const out = prog(t, ph.t1 - 0.25, 0.16);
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
    const h = hands(t);
    $("watch").setAttribute("transform", `translate(${n2(pose[0])},${n2(pose[1])}) rotate(${n2(pose[3])}) scale(${pose[2].toFixed(4)})`);
    $("w-hand-hour").setAttribute("transform", `rotate(${n2(h.hour % 360)})`);
    $("w-hand-min").setAttribute("transform", `rotate(${n2(h.min % 360)})`);
    $("w-hand-gmt").setAttribute("transform", `rotate(${n2(h.gmt % 360)})`);
    $("w-hand-sec").setAttribute("transform", `rotate(${n2(h.sec % 360)})`);
    const date = h.dH > 1.8334 ? "24" : "23";                 // midnight in Moscow comes 1 h 50 min into the day
    if ($("w-date").textContent !== date) $("w-date").textContent = date;

    // which hands step back, and when
    const g1 = win(t, C.four + 0.45, S.s1.t1 - 0.1, 0.3, 0.22);
    const gl = win(t, C.local, C.home - 0.02, 0.2, 0.16);
    const gh = win(t, C.home, S.s3.t1 - 0.12, 0.2, 0.22);
    const gm = win(t, LAP0 - 0.28, LAP1 + 0.1, 0.26, 0.3);
    const gp = win(t, C.point, S.s4.t1 - 0.12, 0.2, 0.22);
    const dimOthers = (1 - 0.74 * g1) * (1 - 0.74 * gh) * (1 - 0.74 * gp);
    $("w-hand-hour").setAttribute("opacity", n2(dimOthers));
    $("w-hand-min").setAttribute("opacity", n2(dimOthers * (1 - gm)));
    $("w-hand-sec").setAttribute("opacity", n2(dimOthers * (1 - gm) * (1 - 0.74 * gl)));
    $("w-hand-gmt").setAttribute("opacity", n2(1 - 0.76 * gl));

    const tri = () => pol(11.05, h.gmt);                       // the middle of the 24-hour hand's triangle

    // ---- scene 1: one, two, three ... four
    const b = [[C.one, 4.98, h.hour], [C.two, 9.3, h.min], [C.three, 7.0, h.sec], [C.four, 11.05, h.gmt]];
    for (let i = 0; i < 4; i++) {
      const el = $("badge" + (i + 1));
      let a = prog(t, b[i][0] - 0.04, 0.12) * (1 - prog(t, S.s1.t1 - 0.32, 0.2));
      if (i < 3) a *= 1 - 0.55 * g1;
      el.setAttribute("opacity", n2(a));
      if (a > 0) {
        const p = pol(b[i][1], b[i][2]);
        const k = (i === 3 ? 1.18 : 1) * (0.5 + 0.5 * back(prog(t, b[i][0] - 0.04, 0.3)));
        el.setAttribute("transform", `translate(${n2(p[0])},${n2(p[1])}) scale(${n2(k)})`);
      }
    }
    pop("s1-a", t, C.two, S.s1.t1 - 0.1);
    pop("s1-b", t, C.four + 0.12, S.s1.t1 - 0.1);

    // ---- scene 2: the route
    const mapA = win(t, S.s2.t0 + 0.1, S.s2.t1 - 0.08, 0.3, 0.22);
    $("map").setAttribute("opacity", n2(mapA));
    const fly0 = S.s2.t0 + 0.4, fly1 = S.s2.t1 - 0.5;
    const fp = sine(prog(t, fly0, fly1 - fly0));
    if (mapA > 0) {
      const L = init.routeLen;
      const at = 0.028 + 0.925 * fp;                           // from just off one city to just short of the other
      const P = init.route.getPointAtLength(L * at), Q = init.route.getPointAtLength(Math.min(L, L * at + 2)),
        Q0 = init.route.getPointAtLength(Math.max(0, L * at - 2));
      const ang = (Math.atan2(Q.y - Q0.y, Q.x - Q0.x) * 180) / Math.PI;
      $("plane").setAttribute("transform", `translate(${n2(P.x)},${n2(P.y)}) rotate(${n2(ang)}) scale(${n2(0.9 + 0.25 * Math.sin(Math.PI * fp))})`);
      $("route-clip-r").setAttribute("width", n2(Math.max(0, P.x - 14)));
      let crossed = 0;
      init.zoneX.forEach((zx, i) => {
        const a = clamp((P.x - zx) / 26);
        if (P.x >= zx) crossed++;
        $("zone" + i).setAttribute("opacity", n2(0.16 + 0.84 * a));
      });
      $("s2-b-v").textContent = "+" + crossed + " H";
      const mins = Math.round(525 * fp);
      $("s2-a-v").textContent = (fp >= 0.999 ? "\u2248 " : "") + Math.floor(mins / 60) + " H " + String(mins % 60).padStart(2, "0");
      const u = prog(t, fly1, 0.55);
      $("city-b").setAttribute("opacity", n2(0.45 + 0.55 * prog(t, fly1 - 0.25, 0.25)));
      $("city-b-ring").setAttribute("r", n2(15 + (u > 0 && u < 1 ? 26 * eo(u) : 0)));
      $("city-b-ring").setAttribute("opacity", n2(u > 0 && u < 1 ? 1 - u : 1));
    }
    pop("s2-a", t, S.s2.t0 + 0.42, S.s2.t1 - 0.1);
    pop("s2-b", t, S.s2.t0 + 0.56, S.s2.t1 - 0.1);
    pop("s2-stamp", t, C.nonstop, S.s2.t1 - 0.1);
    $("s2-note").setAttribute("opacity", n2(0.6 * win(t, C.land - 0.3, S.s2.t1 - 0.1, 0.3, 0.2)));

    // ---- scenes 3 and 4: two times, and the hand that keeps the second one
    // both boxes arrive empty with "two times"; each is filled in when its time is named
    const in3 = t < S.s4.t0;
    const homeAt = in3 ? C.home : C.point;
    const ha = pop("s3-home", t, in3 ? C.times + 0.14 : C.point, in3 ? S.s3.t1 - 0.12 : S.s4.t1 - 0.12);
    elbow("lead-home", [140, 1448], toScreen(pose, tri()), eo(prog(t, homeAt + 0.06, 0.34)), ha * prog(t, homeAt, 0.08));
    const la = pop("s3-local", t, C.times, S.s3.t1 - 0.12);
    elbow("lead-local", [880, 1448], toScreen(pose, pol(9.6, h.min)), eo(prog(t, C.local + 0.06, 0.34)), la * prog(t, C.local, 0.08));
    $("s3-home-v").textContent = t < C.home ? "--:--" : "15:10";
    $("s3-local-v").textContent = t < C.local ? "--:--" : "22:10";

    pop("s4-a", t, S.s4.t0 + 0.3, C.point - 0.02);
    pop("s4-b", t, C.turn - 0.12, S.s4.t1 - 0.12);
    $("s4-a-v").textContent = String(Math.round(h.dH)).padStart(2, "0") + " H";
    $("s4-b-v").textContent = h.p >= 0.999 ? "1 TURN" : h.p <= 0 ? "0 TURN" : h.p.toFixed(2) + " TURN";
    const lapA = prog(t, LAP0, 0.12) * (1 - prog(t, S.s4.t1 - 0.3, 0.25));
    $("lap-arc").setAttribute("opacity", n2(lapA));
    if (lapA > 0) $("lap-arc").setAttribute("d", arc(14.56, G0, G0 + 360 * h.p));

    ring("ping", [
      { t: C.four, at: tri }, { t: C.four + 0.42, at: tri },
      { t: C.home, at: tri }, { t: C.home + 0.42, at: tri },
      { t: C.point, at: tri }, { t: C.point + 0.42, at: tri },
      { t: C.tag + 1.5, at: tri }, { t: C.tag + 1.92, at: tri },
    ], t);
    ring("ping2", [{ t: C.local, at: () => [0, 0], r0: 2, r1: 13.2, d: 0.8 }], t);

    // ---- scene 5: the two colours of the bezel
    const dayOnly = win(t, C.day - 0.05, C.night - 0.02, 0.22, 0.18);
    const nightOnly = win(t, C.night, S.s5.t1 - 0.45, 0.22, 0.3);
    $("dim-night").setAttribute("opacity", n2(0.66 * dayOnly));
    $("dim-day").setAttribute("opacity", n2(0.66 * nightOnly));
    const dp = eio(prog(t, C.day - 0.05, 0.5));
    $("day-arc").setAttribute("opacity", n2(dp > 0 ? 1 - prog(t, C.night - 0.1, 0.2) : 0));
    if (dp > 0) $("day-arc").setAttribute("d", arc(19.47, 93, 93 + 174 * dp));
    pop("s5-day", t, C.day, S.s5.t1 - 0.12);
    pop("s5-night", t, C.night, S.s5.t1 - 0.12);

    // ---- scene 6: the name on a tag
    const tg = $("tag"), tt = t - (C.tag + 0.12);
    if (tt <= 0) tg.setAttribute("opacity", 0);
    else {
      const swing = 2.5 + 11 * Math.exp(-1.5 * tt) * Math.cos(5.4 * tt);
      tg.setAttribute("opacity", n2(prog(tt, 0, 0.18)));
      tg.setAttribute("transform", `translate(884,${n2(822 - 46 * (1 - eo(prog(tt, 0, 0.4))))}) rotate(${n2(swing)},0,-150)`);
    }
    const ca = prog(t, C.tag + 0.55, 0.2), call = $("call");
    call.setAttribute("opacity", n2(ca));
    if (ca > 0) {
      const p = toScreen(pose, tri());
      const cp = eo(prog(t, C.tag + 0.6, 0.36));
      call.setAttribute("transform", `translate(44,${n2(p[1])})`);
      const x1 = lerp(232, p[0] - 44, cp);
      for (const k of ["call-h", "call-p"]) $(k).setAttribute("d", `M232,0 L${n2(x1)},0`);
      $("call-d").setAttribute("cx", n2(x1));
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
      const ca = eo(prog(u, 0.75, 0.35));
      $("end-cta").style.opacity = ca;
      $("end-cta").style.transform = `translateY(${((1 - ca) * 14).toFixed(2)}px)`;
    }
  }

  window.initFilm = async function () {
    await Promise.all([
      document.fonts.load('700 89px "Rubik"', "\u0633\u0627\u0639\u0629"), document.fonts.load('700 89px "Rubik"', "1959"),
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
