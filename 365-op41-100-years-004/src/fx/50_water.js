/* Scene 5: the water rises over the watch (two waves, light on the bottom, shafts, bubbles, a splash, refraction), then drains as scene 6 begins and leaves drops on the crystal.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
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

  // under water the watch floats a little
  function under(t) {
    return t > C.water - 0.25 && t < S.s6.t0 + 0.9 ? clamp((t - (C.water + 0.3)) / 0.8) * (1 - prog(t, S.s6.t0 - 0.2, 0.8)) : 0;
  }
  return {
    name: "water",
    init(ctx) {
      bind(ctx);
      ctx.layers.defs.insertAdjacentHTML("beforeend", `
<linearGradient id="water-body" gradientUnits="userSpaceOnUse" x1="0" y1="600" x2="0" y2="1920">
  <stop offset="0" stop-color="#6FB4CE" stop-opacity="0.30"/><stop offset="0.45" stop-color="#2D6E8E" stop-opacity="0.40"/>
  <stop offset="1" stop-color="#123E58" stop-opacity="0.66"/></linearGradient>
<filter id="caustic1" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse">
  <feTurbulence type="turbulence" baseFrequency="0.0085 0.012" numOctaves="2" seed="11" result="n"/>
  <feOffset id="caustic1-off" in="n" dx="0" dy="0" result="m"/>
  <feColorMatrix in="m" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  -9 0 0 0 1.9"/>
</filter>
<filter id="caustic2" x="0" y="0" width="1080" height="1920" filterUnits="userSpaceOnUse">
  <feTurbulence type="turbulence" baseFrequency="0.014 0.009" numOctaves="1" seed="37" result="n"/>
  <feOffset id="caustic2-off" in="n" dx="0" dy="0" result="m"/>
  <feColorMatrix in="m" type="matrix" values="0 0 0 0 0.85  0 0 0 0 0.95  0 0 0 0 1  -11 0 0 0 2.1"/>
</filter>
<filter id="refract" x="-10%" y="-10%" width="120%" height="120%">
  <feTurbulence type="fractalNoise" baseFrequency="0.16 0.22" numOctaves="2" seed="5" result="n"/>
  <feOffset id="refract-off" in="n" dx="0" dy="0" result="m"/>
  <feDisplacementMap id="refract-map" in="SourceGraphic" in2="m" scale="0" xChannelSelector="R" yChannelSelector="G"/>
</filter>`);
      let bubbles = "", rays = "", splash = "";
      for (let i = 0; i < BUB; i++) bubbles += `<circle id="bb${i}" r="1" fill="#FFFFFF" fill-opacity="0.16" stroke="#FFFFFF" stroke-width="2" stroke-opacity="0.75" opacity="0"/>`;
      for (let i = 0; i < RAYS; i++) rays += `<path id="ray${i}" d="" fill="#FFFFFF" opacity="0"/>`;
      for (let i = 0; i < SPL; i++) splash += `<circle id="sp${i}" r="1" fill="#FFFFFF" stroke="#2C6A88" stroke-width="2" opacity="0"/>`;
      ctx.layers.front.insertAdjacentHTML("beforeend", `
<g id="water" opacity="0">
  <path id="wv-back" d="" fill="#2C6A88" opacity="0.26"/>
  <path id="wv-front" d="" fill="url(#water-body)"/>
  <clipPath id="wv-clip"><path id="wv-clip-p" d=""/></clipPath>
  <g clip-path="url(#wv-clip)">
    <rect id="caustic-a" x="0" y="0" width="1080" height="1920" filter="url(#caustic1)" opacity="0.5"/>
    <rect id="caustic-b" x="0" y="0" width="1080" height="1920" filter="url(#caustic2)" opacity="0.3"/>
    <g id="rays">${rays}</g>
    ${bubbles}
  </g>
  <path id="wv-line" d="" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-linejoin="round" opacity="0.8"/>
  <path id="wv-line2" d="" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round" opacity="0.35"/>
  <g id="splash">${splash}</g>
</g>`);
    },
    pose(t, pose) {
      const und = under(t);
      return [pose[0], pose[1] + und * Math.sin(t * 1.9) * 12, pose[2], pose[3] + und * Math.sin(t * 1.3 + 1) * 1.6];
    },
    frame(t, ctx) {
      water(t, ctx.pose);
      // drops stay on the crystal after the water has gone, and run off
      const dry = prog(t, S.s6.t0 + 0.1, 0.4) * (1 - prog(t, S.s6.t0 + 1.6, 1.6));
      $("w-drops").setAttribute("opacity", n2(dry));
      $("w-drops").setAttribute("transform", `translate(0,${n2(prog(t, S.s6.t0 + 0.6, 2.6) * 4.5)})`);
    },
  };
})());
