/* Look closely.  Three things, one owner, from T.lean0 to T.lensOff1:

   1. the lean-in: through scene 1 the camera comes 13 % closer with a slight tilt, and gives that back before scene 3;
   2. the reading light: one soft band of light travels down the dial, each block of small print brightens as it passes,
      and at T.glint the tiny words at 6 catch the light once, with a small four-point sparkle at their right end;
   3. the loupe: it wanders over the dial, lands on the 6 with a bounce, and then its rim grows past the edges of the
      page: what was in the glass is the close-up of scene 3.  The lens magnifies 2.5 times, which at the camera of
      scene 2 is the scale of scene 3 already, so inside and outside become the same picture and the lens can go.

   Inside the lens is the drawing #w again (<use>), so whatever lives in ctx.layers.watch is not in it: the reading light
   is over before the loupe shows.  This file is the only writer of the opacity of #watch: 0 while the lens covers the
   whole page (the watch would be drawn twice for nothing), 1 at every other time.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, T, $, clamp, lerp, prog, eio, n2, rad, kick, scr;
  function bind(ctx) { ({ F, C, S, T, $ } = ctx); ({ clamp, lerp, prog, eio, n2, rad, kick, scr } = ctx.h); }
  // like prog, for a length that a new voice timing could squeeze to nothing
  const pr = (t, a, d) => prog(t, a, Math.max(d, 0.05));

  // ---- the lean-in
  const LEAN = 0.13, LEAN_X = -10, LEAN_Y = 14, LEAN_TILT = -2.0;   // 13 % closer; px the watch moves; degrees at the middle
  const CROWN_X = 22.45, CROWN_MAX = 1068;                           // right end of the crown (watch units); it stays left of this (px)

  // ---- the reading light (watch units; the dial's radius is 15)
  const BAND_H = 9, BAND_W = 44, BAND_PEAK = 0.45, BAND_ROT = -8, BAND_Y0 = -19, BAND_Y1 = 12.2;
  const LINES = [[-5.55, 10.4, 2.5], [5.95, 9.8, 2.1]];              // y, width, height of the two blocks of small print
  const LINE_PEAK = 0.42, LINE_REACH = 2.6;
  const GLINT_D = 0.24, SIX = [0, 14.0, 3.1, 0.75], STAR = [2.75, 13.95];

  // ---- the loupe
  const R0 = 168, MAG = 2.5, R_END = 2100;                           // lens radius at rest (px), magnification, radius when it has swallowed the page
  const AT6 = [0, 13.6];                                             // where it comes to rest: the words at 6 (watch units)
  const PATH = [[-1, -6], [9, -2], [6, 8], AT6];                     // from the name, round by the 3, down to the 6

  let el = {};
  function put(e, name, v) { e.setAttribute(name, v); }
  function show(e, on) { e.style.display = on ? "" : "none"; }

  return {
    name: "loupe",
    async init(ctx) {
      bind(ctx);
      // the reading light, inside the watch group (moves with the camera)
      ctx.layers.defs.insertAdjacentHTML("beforeend", `
<linearGradient id="sn-g" gradientUnits="userSpaceOnUse" x1="0" y1="${-BAND_H / 2}" x2="0" y2="${BAND_H / 2}">
  <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.5" stop-color="#fff" stop-opacity="${BAND_PEAK}"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="sn-blur" x="-50%" y="-150%" width="200%" height="400%"><feGaussianBlur stdDeviation="0.55"/></filter>
<clipPath id="sn-clip"><circle r="15"/></clipPath>`);
      let s = `<g id="sn" style="display:none"><g clip-path="url(#sn-clip)">
<rect id="sn-band" x="${-BAND_W / 2}" y="${-BAND_H / 2}" width="${BAND_W}" height="${BAND_H}" fill="url(#sn-g)"/>`;
      LINES.forEach((l, i) => { s += `<ellipse id="sn-l${i}" cx="0" cy="${l[0]}" rx="${l[1] / 2}" ry="${l[2] / 2}" fill="#fff" filter="url(#sn-blur)"/>`; });
      s += `<ellipse id="sn-six" cx="${SIX[0]}" cy="${SIX[1]}" rx="${SIX[2]}" ry="${SIX[3]}" fill="#fff" filter="url(#sn-blur)"/></g>
<path id="sn-star" d="M0,-1.5 L0.16,-0.16 L1.5,0 L0.16,0.16 L0,1.5 L-0.16,0.16 L-1.5,0 L-0.16,-0.16 Z" fill="#fff" stroke="#151914" stroke-width="0.05" stroke-opacity="0.5" stroke-linejoin="round"/></g>`;
      ctx.layers.watch.insertAdjacentHTML("beforeend", s);

      // The loupe, in front of the watch.  Behind the glass is the page's own paper (the same picture at the same place,
      // so where the glass shows paper it shows exactly the paper of the page).  That backing is not under #top-mask
      // but cut off at its upper edge (ctx.TOP[0]; above it there is no drawing to hide): in the fade under the handle
      // it has to hide the watch outside completely, or the lens would show a ghost of it there and the hand-off to
      // scene 3 would be seen.  Everything else of the loupe is under #top-mask, so the grown lens can never put dial,
      // rim or handle over the captions.
      ctx.layers.front.insertAdjacentHTML("beforeend", `
<g id="loupe" style="display:none">
  <clipPath id="loupe-clip" clipPathUnits="userSpaceOnUse"><circle id="loupe-cc" r="${R0}"/></clipPath>
  <g mask="url(#top-mask)"><line id="loupe-handle" x1="0" y1="0" x2="0" y2="0" stroke="#151914" stroke-width="30" stroke-linecap="round"/></g>
  <clipPath id="loupe-below" clipPathUnits="userSpaceOnUse"><rect x="0" y="${ctx.TOP[0]}" width="1080" height="${1920 - ctx.TOP[0]}"/></clipPath>
  <g clip-path="url(#loupe-below)"><g clip-path="url(#loupe-clip)"><image id="loupe-paper" x="0" y="0" width="1080" height="1920" preserveAspectRatio="none"/></g></g>
  <g mask="url(#top-mask)">
    <g clip-path="url(#loupe-clip)"><use id="loupe-use" href="#w"/></g>
    <circle id="loupe-ring" r="${R0}" fill="none" stroke="#151914" stroke-width="13"/>
    <circle id="loupe-ring2" r="${R0 - 11}" fill="none" stroke="#FFFFFF" stroke-width="3" opacity="0.7"/>
    <path id="loupe-glint" d="" fill="none" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round"/>
  </g>
</g>`);
      ["sn", "sn-band", "sn-l0", "sn-l1", "sn-six", "sn-star", "loupe", "loupe-cc", "loupe-handle", "loupe-paper", "loupe-use",
        "loupe-ring", "loupe-ring2", "loupe-glint", "watch"].forEach((id) => { el[id] = $(id); });
      // the paper has to be there before the first frame is drawn (init is awaited)
      const im = el["loupe-paper"], src = $("paper").src;
      await new Promise((res) => {
        im.addEventListener("load", res, { once: true });
        im.addEventListener("error", res, { once: true });
        im.setAttribute("href", src);
      });
      if (im.decode) { try { await im.decode(); } catch (e) { /* drawn when it is ready */ } }
    },

    // ---- the lean-in: identity before T.lean0 and from S.s3.t0 - 0.1 on
    pose(t, pose) {
      if (t <= T.lean0 || t >= S.s3.t0 - 0.1) return pose;
      const p = pr(t, T.lean0, S.s1.t1 - T.lean0);
      const w = eio(p) * (1 - eio(prog(t, S.s3.t0 - 0.45, 0.3)));   // in through scene 1, given back before scene 3
      if (w <= 0 && p >= 1) return pose;
      const out = [pose[0] + LEAN_X * w, pose[1] + LEAN_Y * w, pose[2] * (1 + LEAN * w), pose[3] + (p < 1 ? LEAN_TILT * Math.sin(Math.PI * p) : 0)];
      // whatever the scene's own push-in adds, the crown stays in the frame
      const over = scr(out, CROWN_X, 0)[0] - CROWN_MAX;
      if (over > 0) out[0] -= over * w;
      return out;
    },

    frame(t, ctx) {
      // ---------------------------------------------------------------- the reading light
      const snOn = t > T.lean0 - 0.1 && t < Math.min(T.glint + 0.5, T.loupeIn + 0.1);
      show(el.sn, snOn);
      if (snOn) {
        const u = pr(t, T.lean0, S.s1.t1 - 0.55 - T.lean0);
        const y = lerp(BAND_Y0, BAND_Y1, u * u * (3 - 2 * u));
        const ba = Math.sin(Math.PI * u);
        show(el["sn-band"], ba > 0.004);
        put(el["sn-band"], "transform", `translate(0,${n2(y)}) rotate(${BAND_ROT})`);
        put(el["sn-band"], "opacity", n2(ba));
        LINES.forEach((l, i) => {
          const a = LINE_PEAK * Math.exp(-Math.pow((y - l[0]) / LINE_REACH, 2));
          show(el["sn-l" + i], a > 0.004);
          put(el["sn-l" + i], "opacity", n2(a));
        });
        // the near miss: the words at 6 catch the light once, with a small star at their right end
        const v = (t - T.glint) / GLINT_D, fl = v > 0 && v < 1 ? Math.sin(Math.PI * v) : 0;
        show(el["sn-six"], fl > 0.004);
        show(el["sn-star"], fl > 0.004);
        put(el["sn-six"], "opacity", n2(0.75 * fl));
        put(el["sn-star"], "opacity", n2(Math.min(1, fl * 1.6)));
        put(el["sn-star"], "transform", `translate(${STAR[0]},${STAR[1]}) rotate(${n2(clamp(v) * 70)}) scale(${n2(0.35 + 0.75 * fl)})`);
      }

      // ---------------------------------------------------------------- the loupe
      const la = prog(t, T.loupeIn, 0.25) * (1 - pr(t, T.lensOff0, T.lensOff1 - T.lensOff0));
      const lpOn = la > 0 && t < T.lensOff1;
      show(el.loupe, lpOn);
      if (!lpOn) { put(el.watch, "opacity", 1); return; }
      put(el.loupe, "opacity", n2(la));

      // where the lens is on the dial (watch units): it lands at T.loupeLand whatever the length of the scene
      const pts = S.s3.t0 - S.s2.t0 < 0.9 ? [PATH[0], AT6] : PATH;
      const u = eio(pr(t, S.s2.t0 - 0.1, T.loupeLand - (S.s2.t0 - 0.1)));
      const seg = Math.min(pts.length - 2, Math.floor(u * (pts.length - 1))), v = eio(u * (pts.length - 1) - seg);
      const wx = lerp(pts[seg][0], pts[seg + 1][0], v), wy = lerp(pts[seg][1], pts[seg + 1][1], v);

      // the swallow: 0 a loupe ... 1 the lens is the whole page.  The radius grows at a constant rate, so the rim takes
      // four or five frames to cross the page; the place and the picture inside ease over to those of scene 3.
      const gl = prog(t, T.swallow0, T.swallowD), g = eio(gl), k = 1 + 3 * g;
      const Pc = ctx.pose, P3 = ctx.cam.poseOf("s3", t);
      const a = scr(Pc, wx, wy), b = scr(P3, wx, wy);
      const sx = lerp(a[0], b[0], g), sy = lerp(a[1], b[1], g);
      const bounce = 1 + 0.07 * kick(t - T.loupeLand, 4, 0.35);
      const rr = R0 * bounce * Math.exp(Math.log(R_END / R0) * gl);

      [el["loupe-cc"], el["loupe-ring"], el["loupe-ring2"]].forEach((e) => { put(e, "cx", n2(sx)); put(e, "cy", n2(sy)); });
      put(el["loupe-cc"], "r", n2(rr));
      put(el["loupe-ring"], "r", n2(rr));
      put(el["loupe-ring"], "stroke-width", n2(13 * k));
      put(el["loupe-ring2"], "r", n2(rr - 11 * k));
      put(el["loupe-ring2"], "stroke-width", n2(3 * k));
      const h = el["loupe-handle"];                             // it follows the rim, out of the page
      put(h, "x1", n2(sx + rr * 0.72)); put(h, "y1", n2(sy + rr * 0.72));
      put(h, "x2", n2(sx + rr * 1.75)); put(h, "y2", n2(sy + rr * 1.75));
      put(h, "stroke-width", n2(30 * k));
      const gi = el["loupe-glint"];
      show(gi, g < 0.99);
      put(gi, "d", `M${n2(sx - rr * 0.62)},${n2(sy - rr * 0.38)} A${n2(rr * 0.74)},${n2(rr * 0.74)} 0 0 1 ${n2(sx - rr * 0.2)},${n2(sy - rr * 0.7)}`);
      put(gi, "opacity", n2(0.55 * (1 - g)));
      put(gi, "stroke-width", n2(7 * (1 + g)));

      // the same drawing again, enlarged about the point under the lens.  Written the way the core writes the transform
      // of #watch, so that once the camera has arrived (S.s3.t0 + 0.65) the two are the same picture to the pixel.
      const sc = g >= 1 ? P3[2] : Math.exp(lerp(Math.log(Pc[2] * MAG), Math.log(P3[2]), g));
      const tilt = lerp(Pc[3], P3[3], g), ca = Math.cos(rad(tilt)), sa = Math.sin(rad(tilt));
      const ox = sx - (wx * ca - wy * sa) * sc, oy = sy - (wx * sa + wy * ca) * sc;
      put(el["loupe-use"], "transform", `translate(${n2(ox)},${n2(oy)}) rotate(${n2(tilt)}) scale(${sc.toFixed(4)})`);

      // While the lens covers the page the watch outside is not drawn (it would be drawn twice for nothing).  Covered:
      // the corner of the drawing's part of the page (below ctx.TOP[0]) farthest from the lens is inside its inner ring.
      const far = Math.hypot(Math.max(sx, 1080 - sx), Math.max(sy - ctx.TOP[0], 1920 - sy));
      put(el.watch, "opacity", rr - 12.5 * k - 2 > far && t < T.lensOff0 - 0.02 ? 0 : 1);
    },
  };
})());
