/* The years: 1926 turns over to 2026, digit by digit.
   One effect of the film; the contract is at the top of src/film.js. */
FX.add((function () {
  "use strict";
  let F, C, S, $, clamp, lerp, prog, eio, eo, back, win, rnd, n2;
  function bind(ctx) { ({ F, C, S, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, win, rnd, n2 } = ctx.h); }
  return {
    name: "years",
    init(ctx) {
      bind(ctx);
      let clips = "", digits = "";
      [["1", "2"], ["9", "0"], ["2", "2"], ["6", "6"]].forEach(([a, b], k) => {
        const x = -138 + k * 92;
        clips += `<clipPath id="yr-clip${k}"><rect x="${x - 50}" y="-128" width="100" height="160"/></clipPath>`;
        digits += `<g clip-path="url(#yr-clip${k})"><g id="yr-c${k}"><text class="yr" x="${x}" y="0">${a}</text><text class="yr" x="${x}" y="176">${b}</text></g></g>`;
      });
      ctx.layers.front.insertAdjacentHTML("beforeend",
        `<g id="yr" opacity="0" transform="translate(540,820)">${clips}${digits}<text class="yr2" id="yr-sub" x="0" y="74" opacity="0">THE OYSTER · 100 YEARS</text></g>`);
    },
    frame(t) {
      $("yr").setAttribute("opacity", n2(win(t, C.age - 0.15, S.s6.t0 + 0.15, 0.25, 0.3)));
      for (let k = 0; k < 4; k++) {
        const u = k < 2 ? back(prog(t, C.yrs - 0.05 + k * 0.12, 0.5)) : 0;
        $("yr-c" + k).setAttribute("transform", `translate(0,${n2(-176 * u)})`);
      }
      $("yr-sub").setAttribute("opacity", n2(prog(t, C.yrs + 0.45, 0.3)));
    },
  };
})());
