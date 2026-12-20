/* The hands at 10:10, the sweeping seconds hand and the shine on the bezel.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
  return {
    name: "hands",
    init(ctx) { bind(ctx); },
    frame(t) {
      $("w-hand-hour").setAttribute("transform", "rotate(305.3)");
      $("w-hand-min").setAttribute("transform", `rotate(${n2(60 + t * 0.1)})`);
      // real speed, eight steps a second like the movement
      $("w-hand-sec").setAttribute("transform", `rotate(${n2(186 + Math.floor(t * 8) * 0.75)})`);
      // the hands are lifted off while the camera reads the words at 6
      $("w-hands").setAttribute("opacity", n2(1 - win(t, S.s3.t0 - 0.05, S.s5.t0 + 0.3, 0.35, 0.4)));
      $("w-bezel-shine").setAttribute("transform", `rotate(${n2(Math.sin(t * 0.7) * 14 + (t > S.s5.t0 ? (t - S.s5.t0) * 9 : 0))})`);
    },
  };
})());
