/* The words at 6: 100 YEARS as it is; in scene 3 the usual SWISS MADE is shown in its place (labelled as the usual dial); in scene 4 it flips back.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
  return {
    name: "six",
    init(ctx) { bind(ctx); },
    frame(t) {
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
      $("w-six-hi").setAttribute("opacity", n2(win(t, C.usual - 0.1, S.s4.t1, 0.25, 0.3) * (0.75 + 0.25 * Math.sin(t * 6.5))));
    },
  };
})());
