/* The label boxes at the foot of the picture (markup from build_page.py, ids bx-<scene>) and the tag of the last scene (id tag).
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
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
  return {
    name: "boxes_tag",
    init(ctx) { bind(ctx); },
    frame(t) {
      F.scenes.forEach((sc, i) => {
        if (!$("bx-" + sc.id)) return;
        const tin = sc.id === "s4" ? C.hundred : sc.id === "s3" ? C.swiss - 0.1 : sc.id === "s5" ? C.seal + 0.2 : sc.t0 + 0.5;
        const tout = i === F.scenes.length - 1 ? F.end0 + 1 : sc.id === "s5" ? C.water - 0.2 : sc.t1 - 0.05;
        pop("bx-" + sc.id, t, tin, tout);
      });
      // the last scene: the watch with its name on a tag
      const tg = $("tag"), tt = t - (S.s6.t0 + 0.35);
      if (tt <= 0) { tg.setAttribute("opacity", 0); return; }
      const swing = 2.5 + 11 * Math.exp(-1.5 * tt) * Math.cos(5.4 * tt);
      tg.setAttribute("opacity", n2(prog(tt, 0, 0.18)));
      tg.setAttribute("transform", `translate(872,${n2(800 - 46 * (1 - eo(prog(tt, 0, 0.4))))}) rotate(${n2(swing)},0,-150)`);
    },
  };
})());
