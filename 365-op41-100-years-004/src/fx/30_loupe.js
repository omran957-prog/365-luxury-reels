/* The loupe in scene 2: it wanders over the dial and comes to rest on the 6.  Inside the lens is the same drawing again, enlarged.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
  return {
    name: "loupe",
    init(ctx) {
      bind(ctx);
      ctx.layers.front.insertAdjacentHTML("beforeend", `
<g id="loupe" opacity="0">
  <clipPath id="loupe-clip"><circle id="loupe-cc" r="150"/></clipPath>
  <line id="loupe-handle" x1="0" y1="0" x2="0" y2="0" stroke="#151914" stroke-width="30" stroke-linecap="round"/>
  <circle id="loupe-back" r="150" fill="#EBE6DC"/>
  <g clip-path="url(#loupe-clip)"><use id="loupe-use" href="#w"/></g>
  <circle id="loupe-ring" r="150" fill="none" stroke="#151914" stroke-width="13"/>
  <circle id="loupe-ring2" r="140" fill="none" stroke="#FFFFFF" stroke-width="3" opacity="0.7"/>
  <path id="loupe-glint" d="" fill="none" stroke="#FFFFFF" stroke-width="7" stroke-linecap="round" opacity="0.55"/>
</g>`);
    },
    frame(t, ctx) {
      const pose = ctx.pose;
      const lp = $("loupe"), la = win(t, S.s2.t0 - 0.15, S.s3.t0 + 0.2, 0.25, 0.25);
      lp.setAttribute("opacity", n2(la));
      if (la <= 0) return;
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
    },
  };
})());
