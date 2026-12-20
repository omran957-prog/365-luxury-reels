/* Scene 5: the crown is out, then screws down against the case.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
  return {
    name: "crown",
    init(ctx) { bind(ctx); },
    frame(t) {
      const screw = eio(prog(t, C.seal - 0.1, 0.9));
      $("w-crown-knob").setAttribute("transform", `translate(${n2(1.15 * (1 - screw) * win(t, S.s5.t0 - 0.2, 99, 0.35, 0.1))},0)`);
      $("w-knurl").setAttribute("transform", `translate(0,${n2(((1 - screw) * 5.4) % 0.9)})`);
    },
  };
})());
