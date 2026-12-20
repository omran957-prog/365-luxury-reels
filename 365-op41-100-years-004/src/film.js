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
      if (k < 1) ph._el.style.fontSize = (ph._el.classList.contains("big") ? 212 : 89) * k + "px";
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

  // ------------------------------------------------------------------ water
  // the same pseudo-random number for the same index on every frame
  const rnd = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
  const BUB = 70, SPL = 18, RAYS = 5;
  function surfaceY(x, t, level, amp) {
    return level + amp * (Math.sin(x * 0.011 + t * 2.3) * 16 + Math.sin(x * 0.027 - t * 3.4) * 7 + Math.sin(x * 0.006 + t * 1.3) * 10);
  }
  function wavePath(t, level, amp, phase, closed) {
    let d = "";
    for (let x = -20; x <= 1100; x += 20) d += (x === -20 ? "M" : "L") + x + "," + n2(surfaceY(x + phase, t, level, amp));
    return closed ? d + " L1100,1940 L-20,1940 Z" : d;
  }
  function water(t, pose) {
    const el = $("water");
    const t0 = C.water - 0.25;                                // the water starts just before the word
    const tOut = S.s6.t0 - 0.2;                               // and goes down as the last scene begins
    if (t < t0 || t > S.s6.t0 + 0.9) { el.setAttribute("opacity", 0); $("refract-map").setAttribute("scale", 0); $("w").removeAttribute("filter"); return 0; }
    el.setAttribute("opacity", 1);
    // level: rises from under the frame to above the watch, overshoots, settles; then drains
    const up = prog(t, t0, 1.25), dn = prog(t, tOut, 0.9);
    const rise = 1 - Math.pow(1 - up, 3) + 0.06 * Math.sin(up * Math.PI) * (1 - up);
    const level = lerp(1990, 640, rise) + (dn > 0 ? eio(dn) * 1400 : 0);
    const amp = 1.0 + 1.6 * (1 - up) + 1.2 * Math.sin(Math.PI * dn);
    $("wv-front").setAttribute("d", wavePath(t, level, amp, 0, true));
    $("wv-clip-p").setAttribute("d", wavePath(t, level, amp, 0, true));
    $("wv-back").setAttribute("d", wavePath(t * 0.8 + 3, level - 26, amp * 1.2, 260, true));
    $("wv-line").setAttribute("d", wavePath(t, level, amp, 0, false));
    $("wv-line2").setAttribute("d", wavePath(t * 0.8 + 3, level - 26, amp * 1.2, 260, false));
    // light on the bottom: two sheets of caustics drifting past each other
    $("caustic1-off").setAttribute("dx", n2(Math.sin(t * 0.9) * 60)); $("caustic1-off").setAttribute("dy", n2(-t * 34 % 400));
    $("caustic2-off").setAttribute("dx", n2(-t * 26 % 400)); $("caustic2-off").setAttribute("dy", n2(Math.cos(t * 0.7) * 50));
    const under = clamp((1300 - level) / 500);                // how far the watch is under
    $("caustic-a").setAttribute("opacity", n2(0.17 * under)); $("caustic-b").setAttribute("opacity", n2(0.10 * under));
    // shafts of light from the surface
    for (let i = 0; i < RAYS; i++) {
      const x = 120 + i * 210 + Math.sin(t * 0.5 + i * 1.7) * 60, w = 46 + 30 * rnd(i, 3), lean = 150 + 40 * Math.sin(t * 0.3 + i);
      const r = $("ray" + i);
      r.setAttribute("d", `M${n2(x)},${n2(level)} L${n2(x + w)},${n2(level)} L${n2(x + w * 2.4 - lean)},1940 L${n2(x - lean - w)},1940 Z`);
      r.setAttribute("opacity", n2(under * (0.07 + 0.05 * Math.sin(t * 1.4 + i * 2.1))));
    }
    // bubbles: every one has its own column, size, speed and start; they leave from around the case
    for (let i = 0; i < BUB; i++) {
      const b = $("bb" + i);
      const born = t0 + 0.3 + rnd(i, 1) * 2.9, life = 1.3 + rnd(i, 2) * 1.5;
      const u = (t - born) / life;
      if (u < 0 || u > 1) { b.setAttribute("opacity", 0); continue; }
      const side = rnd(i, 4) < 0.5 ? -1 : 1;
      const x0 = pose[0] + side * (120 + rnd(i, 5) * 300) * (pose[2] / 20);
      const y0 = pose[1] + (rnd(i, 6) - 0.3) * 520;
      const y = y0 - u * (500 + rnd(i, 7) * 500);
      const x = x0 + Math.sin(u * 9 + i) * (10 + 16 * rnd(i, 8));
      const r = (4 + rnd(i, 9) * 15) * (0.6 + 0.6 * u);
      b.setAttribute("cx", n2(x)); b.setAttribute("cy", n2(y)); b.setAttribute("r", n2(r));
      b.setAttribute("opacity", n2(y < level + 8 ? 0 : Math.min(1, u * 7) * (1 - Math.pow(u, 5))));
    }
    // the splash where the surface passes the case
    for (let i = 0; i < SPL; i++) {
      const s = $("sp" + i), ts = t0 + 0.5 + rnd(i, 11) * 0.35, u = (t - ts) / 0.75;
      if (u < 0 || u > 1) { s.setAttribute("opacity", 0); continue; }
      const vx = (rnd(i, 12) - 0.5) * 760, vy = -(360 + rnd(i, 13) * 520);
      const x = pose[0] + (rnd(i, 14) - 0.5) * 480 + vx * u * 0.75, y = 1560 + vy * u * 0.75 + 1500 * u * u * 0.5;
      s.setAttribute("cx", n2(x)); s.setAttribute("cy", n2(y)); s.setAttribute("r", n2(5 + rnd(i, 15) * 9));
      s.setAttribute("opacity", n2(1 - u));
    }
    // the watch seen through moving water
    const k = under * (1 - dn);
    if (k > 0.01) {
      $("w").setAttribute("filter", "url(#refract)");
      $("refract-map").setAttribute("scale", n2(0.55 * k));
      $("refract-off").setAttribute("dx", n2(Math.sin(t * 1.7) * 3)); $("refract-off").setAttribute("dy", n2((t * 5) % 30));
    } else { $("w").removeAttribute("filter"); $("refract-map").setAttribute("scale", 0); }
    return under * (1 - dn);
  }

  // ------------------------------------------------------------------ one frame
  function seek(t) {
    const pose = watchPose(t);
    // under water the watch floats a little
    const und = t > C.water - 0.25 && t < S.s6.t0 + 0.9 ? clamp((t - (C.water + 0.3)) / 0.8) * (1 - prog(t, S.s6.t0 - 0.2, 0.8)) : 0;
    const bobY = und * Math.sin(t * 1.9) * 12, bobR = und * Math.sin(t * 1.3 + 1) * 1.6;
    $("watch").setAttribute("transform", `translate(${n2(pose[0])},${n2(pose[1] + bobY)}) rotate(${n2(pose[3] + bobR)}) scale(${pose[2].toFixed(4)})`);

    // ---- the hands at 10:10; the seconds hand sweeps (real speed, eight steps a second like the movement)
    $("w-hand-hour").setAttribute("transform", "rotate(305.3)");
    $("w-hand-min").setAttribute("transform", `rotate(${n2(60 + t * 0.1)})`);
    $("w-hand-sec").setAttribute("transform", `rotate(${n2(186 + Math.floor(t * 8) * 0.75)})`);
    // the hands are lifted off while the camera reads the words at 6
    $("w-hands").setAttribute("opacity", n2(1 - win(t, S.s3.t0 - 0.05, S.s5.t0 + 0.3, 0.35, 0.4)));
    $("w-bezel-shine").setAttribute("transform", `rotate(${n2(Math.sin(t * 0.7) * 14 + (t > S.s5.t0 ? (t - S.s5.t0) * 9 : 0))})`);

    // ---- the words at 6: 100 YEARS as it is; in scene 3 the usual SWISS MADE is shown in its place; in scene 4 it flips back
    const toSwiss = eio(prog(t, S.s3.t0 + 0.15, 0.4)), back100 = eio(prog(t, C.hundred - 0.12, 0.5));
    const swiss = toSwiss * (1 - back100);
    // the flip: one text is squeezed flat on its own line and only then the other opens, like a card turning
    const sw = clamp(2 * swiss - 1), hu = clamp(1 - 2 * swiss);
    const fl = (u) => `translate(0,14.0) scale(1,${n2(Math.max(0.02, u))}) translate(0,-14.0)`;
    $("w-six-swiss").setAttribute("opacity", sw > 0 ? 1 : 0);
    $("w-six-100").setAttribute("opacity", hu > 0 ? 1 : 0);
    $("w-six-swiss").setAttribute("transform", fl(sw));
    $("w-six-100").setAttribute("transform", fl(hu));
    const pulse = t > C.hundred ? 1 + 0.16 * Math.exp(-3.2 * (t - C.hundred)) * Math.cos(15 * (t - C.hundred)) : 1;
    if (pulse !== 1) $("w-six-100").setAttribute("transform", `translate(0,14.0) scale(${n2(pulse)}) translate(0,-14.0)`);
    $("w-six-hi").setAttribute("opacity", n2((win(t, C.usual - 0.1, S.s4.t1, 0.25, 0.3)) * (0.75 + 0.25 * Math.sin(t * 6.5))));

    // ---- the loupe in scene 2: it wanders over the dial and comes to rest on the 6
    const lp = $("loupe"), la = win(t, S.s2.t0 - 0.15, S.s3.t0 + 0.2, 0.25, 0.25);
    lp.setAttribute("opacity", n2(la));
    if (la > 0) {
      const u = eio(prog(t, S.s2.t0 - 0.1, S.s3.t0 - S.s2.t0 + 0.1));
      // path in watch units: from the name, round by the 3, down to the 6
      const pts = [[-1, -6], [9, -2], [6, 8], [0, 13.6]];
      const seg = Math.min(pts.length - 2, Math.floor(u * (pts.length - 1))), v = u * (pts.length - 1) - seg;
      const wx = lerp(pts[seg][0], pts[seg + 1][0], eio(v)), wy = lerp(pts[seg][1], pts[seg + 1][1], eio(v));
      const sx = pose[0] + wx * pose[2], sy = pose[1] + wy * pose[2], rr = 168, m = 2.5;
      ["loupe-cc", "loupe-back", "loupe-ring"].forEach((id) => { $(id).setAttribute("cx", n2(sx)); $(id).setAttribute("cy", n2(sy)); $(id).setAttribute("r", rr); });
      $("loupe-ring2").setAttribute("cx", n2(sx)); $("loupe-ring2").setAttribute("cy", n2(sy)); $("loupe-ring2").setAttribute("r", rr - 11);
      $("loupe-handle").setAttribute("x1", n2(sx + rr * 0.72)); $("loupe-handle").setAttribute("y1", n2(sy + rr * 0.72));
      $("loupe-handle").setAttribute("x2", n2(sx + rr * 1.75)); $("loupe-handle").setAttribute("y2", n2(sy + rr * 1.75));
      $("loupe-glint").setAttribute("d", `M${n2(sx - rr * 0.62)},${n2(sy - rr * 0.38)} A${rr * 0.74},${rr * 0.74} 0 0 1 ${n2(sx - rr * 0.2)},${n2(sy - rr * 0.7)}`);
      // the same drawing again, enlarged about the point under the lens
      const sc = pose[2] * m;
      $("loupe-use").setAttribute("transform", `translate(${n2(sx - wx * sc)},${n2(sy - wy * sc)}) scale(${sc.toFixed(4)})`);
    }

    // ---- scene 5: the crown screws down, then the water comes
    const screw = eio(prog(t, C.seal - 0.1, 0.9));
    $("w-crown-knob").setAttribute("transform", `translate(${n2(1.15 * (1 - screw) * win(t, S.s5.t0 - 0.2, 99, 0.35, 0.1))},0)`);
    $("w-knurl").setAttribute("transform", `translate(0,${n2(((1 - screw) * 5.4) % 0.9)})`);
    const wet = water(t, pose);
    // drops stay on the crystal after the water has gone, and run off
    const dry = prog(t, S.s6.t0 + 0.1, 0.4) * (1 - prog(t, S.s6.t0 + 1.6, 1.6));
    $("w-drops").setAttribute("opacity", n2(dry));
    $("w-drops").setAttribute("transform", `translate(0,${n2(prog(t, S.s6.t0 + 0.6, 2.6) * 4.5)})`);

    // ---- the years: 1926 turns over to 2026, digit by digit
    const yr = $("yr"), ya = win(t, C.age - 0.15, S.s6.t0 + 0.15, 0.25, 0.3);
    yr.setAttribute("opacity", n2(ya));
    for (let k = 0; k < 4; k++) {
      const u = k < 2 ? back(prog(t, C.yrs - 0.05 + k * 0.12, 0.5)) : 0;
      $("yr-c" + k).setAttribute("transform", `translate(0,${n2(-176 * u)})`);
    }
    $("yr-sub").setAttribute("opacity", n2(prog(t, C.yrs + 0.45, 0.3)));

    // ---- the boxes at the foot of the picture
    F.scenes.forEach((sc, i) => { if ($("bx-" + sc.id)) pop("bx-" + sc.id, t, sc.id === "s4" ? C.hundred : sc.id === "s3" ? C.swiss - 0.1 : sc.id === "s5" ? C.seal + 0.2 : sc.t0 + 0.5,
      i === F.scenes.length - 1 ? F.end0 + 1 : sc.id === "s5" ? C.water - 0.2 : sc.t1 - 0.05); });

    // ---- the last scene: the watch with its name on a tag
    const tg = $("tag"), tt = t - (S.s6.t0 + 0.35);
    if (tt <= 0) tg.setAttribute("opacity", 0);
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
