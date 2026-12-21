/* The foot of the picture and the call to action.
     - the label boxes (markup from build_page.py, ids bx-<scene>), on the moments of the picture, not of the scenes;
     - the keyword chip: a small pill with a speech bubble and «100», on screen long before the voice asks for a comment;
     - the tag of the last scene (id tag), and IN STOCK stamped on it;
     - the comment field the chip turns into, and the dial's own 100 that flies into it on the spoken «100».
   This file is the only writer of the bx-* boxes and of #tag.  Everything it adds has an id that starts with cta-.
   One effect of the film; the contract is at the top of src/film.js.

   Whatever is not on screen is taken out with display="none", not only made transparent: an invisible group that
   lies over a visible one changes how the browser blends the visible one's edges, and a frame would then depend on
   which frames were drawn before it. */
FX.add((function () {
  "use strict";
  // The keyword is shown early.  On the previous reel most of the viewers who were still watching left as soon as
  // the spoken call to action began, so «100» must already be on screen by then.  false: no chip, and the comment
  // field simply pops at T.field.
  const EARLY_CHIP = true;

  const INK = "#151914", BLUE = "#27488A", GREEN = "#325046", CREAM = "#F7F2EB", GREY = "#9D988C", SHADE = "#5C4E38";
  const CHIP = { x: 150, y: 1530, w: 168, h: 74 };            // the chip at rest: x 66-234, y 1493-1567
  const FIELD = { x: 540, y: 1520, w: 500, h: 100 };          // the comment field: x 290-790, y 1470-1570
  const CHIP_AFTER = 0.7;                                     // the chip pops this long after the last flap has lifted (T.flip2_land)
  const HINT_GONE = 0.15;                                     // WRITE A COMMENT has faded this long before the 100 lands
  const LAND_X = 428;                                         // where the middle of the written 100 sits in the field (screen px)
  const SIX = [-1.63, 14.0];                                  // the middle of the digits of the dial's 100 YEARS (watch units)
  const TAG_X = 869;                                          // 3 px left of where it used to hang: on its first swing back the first line's box passed x 1020
  const STAMP = { x: 0, y: 101.5, rot: -3, w: 204, h: 36, from: 1.75 };   // on the tag, in the tag's own px: under the first line, inside the outline

  let F, C, S, T, $, clamp, lerp, prog, eio, eo, back, n2, spring, scr;
  function bind(ctx) { ({ F, C, S, T, $ } = ctx); ({ clamp, lerp, prog, eio, eo, back, n2, spring, scr } = ctx.h); }
  const n3 = (v) => (Math.round(v * 1000) / 1000).toString();
  const els = {};
  const g = (id) => els[id] || (els[id] = $(id));
  // on screen or out of the page; answers with `on`
  function show(el, on) {
    if (!on) el.setAttribute("display", "none"); else if (el.hasAttribute("display")) el.removeAttribute("display");
    return on;
  }
  function alpha(el, a, name = "opacity") {
    if (a >= 0.995) { if (el.hasAttribute(name)) el.removeAttribute(name); } else el.setAttribute(name, n2(a));
  }

  // this effect's own moments, worked out once from the shared ones
  let K = null;
  function moments() {
    const chipIn = T.flip2_land + CHIP_AFTER;
    return {
      box: {
        s3: [C.swiss - 0.1, T.flip2_0 + 0.05],                // USUALLY AT 6: while the paper flaps read SWISS MADE, also across the start of s4
        s4: [T.flip2_land + 0.05, S.s4.t1 - 0.05],            // THIS YEAR AT 6: with the label, once the last flap is gone
        s5: [T.crownMacro ? T.seat : C.seal + 0.2, C.water - 0.2, 0.08],   // SCREWED DOWN: with the jolt as the crown comes home, so it snaps in
      },
      chipIn,
      chip: EARLY_CHIP && chipIn + 0.6 < T.field,             // no chip if a new voice timing leaves it no time
      morph: clamp(T.fly0 - T.field - 0.04, 0.16, 0.34),      // how long the chip takes to become the field; done before the 100 leaves the dial
      fieldOut: F.end0 + 0.3,
    };
  }

  // ------------------------------------------------------------------ the label boxes
  function pop(id, t, tin, tout, fin = 0.16) {
    const el = g(id);
    if (!el) return;
    const a = prog(t, tin, fin) * (1 - prog(t, tout - 0.18, 0.18));
    if (!show(el, a > 0)) return;
    alpha(el, a);
    el.setAttribute("transform", `translate(${el.dataset.cx},${el.dataset.cy}) scale(${n3(0.84 + 0.16 * back(prog(t, tin, 0.32)))})`);
  }

  // ------------------------------------------------------------------ the tag, and the stamp on it
  function tag(t) {
    const tg = g("tag"), tt = t - T.tagIn, u = t - T.stamp;
    if (!show(tg, tt > 0)) return;
    // it drops on its string and swings out; the blow of the stamp sets it swinging again.  The blow sends its foot to
    // the left first: the other way the first line would leave the safe area (x 1020) for a few frames
    const swing = 2.5 + 11 * Math.exp(-1.5 * tt) * Math.cos(5.4 * tt) + (u > 0 ? 7 * Math.exp(-3.2 * u) * Math.sin(10 * u) : 0);
    alpha(tg, prog(tt, 0, 0.18));
    tg.setAttribute("transform", `translate(${TAG_X},${n2(800 - 46 * (1 - eo(prog(tt, 0, 0.4))))}) rotate(${n2(swing)},0,-150)`);
    // the stamp comes down in four frames and gives a little as it hits.  It starts at 1.75 times its size: any larger
    // and its words would be outside the safe area on the first frames
    const st = g("cta-stamp"), p = prog(t, T.stamp - 0.13, 0.13);
    if (!show(st, p > 0)) return;
    const k = 1 + (STAMP.from - 1) * (1 - p) * (1 - p) - (u > 0 ? 0.06 * Math.exp(-16 * u) : 0);
    alpha(st, Math.min(1, 2.5 * p));
    st.setAttribute("transform", `translate(${STAMP.x},${STAMP.y}) rotate(${STAMP.rot}) scale(${n3(k)})`);
  }

  // ------------------------------------------------------------------ the chip, and the comment field it becomes
  // One pill serves both, so there are never two calls to action on screen: m = 0 is the chip, m = 1 the field.
  function field(t) {
    const fg = g("cta-field");
    const tIn = K.chip ? K.chipIn : T.field;
    if (!show(fg, t > tIn && t < K.fieldOut)) return;
    let m = 1, k = 1, a = 1;
    if (K.chip) {
      m = prog(t, T.field, K.morph);
      k = 0.55 + 0.45 * spring(t - K.chipIn, 3.2, 0.42);      // the chip pops once, with a small spring, then sits still
      a = prog(t, K.chipIn, 0.1);
    } else {
      k = 0.84 + 0.16 * back(prog(t, T.field, 0.3));
      a = prog(t, T.field, 0.16);
    }
    // it glides to the middle while it grows; the size overshoots a little, like a pop
    const ep = eo(m), es = back(m);
    const x = lerp(CHIP.x, FIELD.x, ep), y = lerp(CHIP.y, FIELD.y, ep);
    const w = lerp(CHIP.w, FIELD.w, es), h = lerp(CHIP.h, FIELD.h, es);
    // the 100 lands: the field gives; the send button is pressed: the field hops
    const ul = t - T.flyLand, us = t - T.send;
    const squash = ul > 0 ? 1 - 0.1 * Math.exp(-11 * ul) * Math.cos(26 * ul) : 1;
    const hop = us > 0 ? -14 * Math.exp(-5 * us) * Math.abs(Math.sin(9 * us)) : 0;
    alpha(fg, a * (1 - prog(t, K.fieldOut - 0.2, 0.2)));
    fg.setAttribute("transform", `translate(${n2(x)},${n2(y + hop)}) scale(${n3(k)},${n3(k * squash)})`);

    const pill = g("cta-pill"), sh = g("cta-pill-sh");
    for (const [el, dx, dy] of [[pill, 0, 0], [sh, lerp(3, 4, m), lerp(4, 6, m)]]) {
      el.setAttribute("x", n2(-w / 2 + dx)); el.setAttribute("y", n2(-h / 2 + dy));
      el.setAttribute("width", n2(w)); el.setAttribute("height", n2(h)); el.setAttribute("rx", n2(h / 2));
    }
    sh.setAttribute("fill-opacity", n3(lerp(0.13, 0.16, m)));
    pill.setAttribute("fill-opacity", n3(lerp(0.92, 1, prog(m, 0, 0.12))));   // the chip lets a little of the water through; solid as soon as it moves over the watch's ink
    pill.setAttribute("stroke-width", n2(lerp(2.4, 2.6, m)));

    // what the chip says: a speech bubble and the word.  It stays at the left end and is gone before the field's own words come
    const cc = g("cta-chipc");
    if (show(cc, K.chip && m < 0.4)) {
      alpha(cc, 1 - prog(m, 0, 0.4));
      cc.setAttribute("transform", `translate(${n2(-w / 2 + CHIP.w / 2)},0)`);
    }
    // what the field says
    const fc = g("cta-fieldc");
    if (!show(fc, !K.chip || m > 0.45)) return;
    alpha(fc, K.chip ? prog(m, 0.45, 0.55) : 1);
    const hint = g("cta-hint"), ha = 1 - prog(t, T.flyLand - HINT_GONE - 0.15, 0.15);   // gone before the 100 comes down over it
    if (show(hint, ha > 0)) { hint.setAttribute("x", n2(-w / 2 + 60)); alpha(hint, ha, "fill-opacity"); }
    const sp = us > 0 ? 1 + 0.25 * Math.exp(-7 * us) * Math.sin(14 * us) : 1;
    g("cta-send").setAttribute("transform", `translate(${n2(w / 2 - 45)},0) scale(${n3(sp)})`);
    show(g("cta-in100"), ul >= 0);                            // the word, written
    show(g("cta-caret"), ul >= 0 && Math.floor(ul * 2.4) % 2 === 0);
  }

  // ------------------------------------------------------------------ the dial's 100 flies into the field
  // A copy: the dial keeps its own 100 YEARS.  Blue from its first frame, so there is never a second white print on the dial.
  function fly(t, pose) {
    const el = g("cta-fly"), ring = g("cta-ring"), ul = t - T.flyLand;
    if (show(el, t >= T.fly0 && ul < 0)) {
      const e = eio(prog(t, T.fly0, T.flyLand - T.fly0));
      const p0 = scr(pose, SIX[0], SIX[1]), p1 = [p0[0], p0[1] - 120], p2 = [LAND_X, FIELD.y];   // up first, then down into the field
      const q = (i) => (1 - e) * (1 - e) * p0[i] + 2 * e * (1 - e) * p1[i] + e * e * p2[i];
      // it starts as large and as wide as the print (0.62 units, set 1.46 wide), swells toward the viewer, lands at 60 px
      const size = lerp(0.62 * pose[2], 60, e) * (1 + 0.9 * Math.sin(Math.PI * e));
      el.setAttribute("font-size", n2(size));
      el.setAttribute("y", n2(size * lerp(0.355, 1 / 3, e)));  // baseline under the middle of the digits
      // a cream edge keeps the blue readable over the dark dial and the gold; it goes once the word is over the cream field
      el.setAttribute("stroke-width", n2(Math.min(10, 0.3 * size) * (1 - prog(e, 0.82, 0.18))));
      el.setAttribute("transform", `translate(${n2(q(0))},${n2(q(1))}) rotate(${n2(pose[3] * (1 - e))}) scale(${n3(lerp(1.46, 1, e))},1)`);
    }
    const rv = prog(ul, 0, 0.55);
    if (show(ring, ul > 0 && rv < 1)) {
      ring.setAttribute("r", n2(60 + 420 * eo(rv)));
      ring.setAttribute("stroke-width", n2(1 + 7 * (1 - rv)));
      ring.setAttribute("stroke-opacity", n3(0.8 * (1 - rv)));
    }
  }

  return {
    name: "boxes_tag",
    init(ctx) {
      bind(ctx);
      K = moments();
      // ---- stamp ink: the same holes on every frame (fixed seed), in the stamp's own space, so they swing with the tag
      ctx.layers.defs.insertAdjacentHTML("beforeend",
        `<filter id="cta-ink" x="-10%" y="-30%" width="120%" height="160%" color-interpolation-filters="sRGB">` +
        `<feTurbulence type="fractalNoise" baseFrequency="0.55 0.8" numOctaves="2" seed="26" result="n"/>` +
        `<feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -7 4.6" result="m"/>` +
        `<feComposite in="SourceGraphic" in2="m" operator="in"/></filter>`);
      // ---- the tag: its second line is left empty for the stamp, which lives inside the tag and swings with it
      const tg = $("tag"), tg2 = tg.querySelector(".tg2");
      if (tg2) tg2.setAttribute("display", "none");
      tg.setAttribute("display", "none");
      tg.insertAdjacentHTML("beforeend",
        `<g id="cta-stamp" display="none"><g filter="url(#cta-ink)">` +
        `<rect x="${-STAMP.w / 2}" y="${-STAMP.h / 2}" width="${STAMP.w}" height="${STAMP.h}" rx="6" fill="none" stroke="${GREEN}" stroke-width="3.5"/>` +
        `<text x="2.5" y="9" font-weight="800" font-size="26" letter-spacing="5" fill="${GREEN}">IN STOCK</text></g></g>`);
      F.scenes.forEach((sc) => { const b = $("bx-" + sc.id); if (b) b.setAttribute("display", "none"); });
      // ---- in front of every other effect (this file is the last to add to layers.front, so also above the water)
      const bx = -CHIP.w / 2 + 38, dx = 30;                   // the bubble's middle and the digits' middle, from the chip's middle
      ctx.layers.front.insertAdjacentHTML("beforeend",
        `<circle id="cta-ring" display="none" cx="${FIELD.x}" cy="${FIELD.y}" r="60" fill="none" stroke="${BLUE}"/>` +
        `<g id="cta-field" display="none">` +
        `<rect id="cta-pill-sh" fill="${SHADE}"/>` +
        `<rect id="cta-pill" fill="${CREAM}" stroke="${INK}"/>` +
        `<g id="cta-chipc" display="none">` +
        `<path d="M${bx - 12},-17 H${bx + 12} Q${bx + 20},-17 ${bx + 20},-9 V1 Q${bx + 20},9 ${bx + 12},9 H${bx - 3} L${bx - 13},18 L${bx - 11},9 H${bx - 12} Q${bx - 20},9 ${bx - 20},1 V-9 Q${bx - 20},-17 ${bx - 12},-17 Z" ` +
        `fill="${CREAM}" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>` +
        [-9, 0, 9].map((d) => `<circle cx="${bx + d}" cy="-4" r="2.4" fill="${INK}"/>`).join("") +
        `<text x="${dx}" y="15" font-weight="800" font-size="42" fill="${BLUE}">100</text></g>` +
        `<g id="cta-fieldc" display="none">` +
        `<text id="cta-hint" y="9" font-weight="500" font-size="25" letter-spacing="1.5" style="text-anchor:start" fill="${GREY}">WRITE A COMMENT</text>` +
        `<text id="cta-in100" display="none" x="${LAND_X - FIELD.x}" y="20" font-weight="800" font-size="60" fill="${BLUE}">100</text>` +
        `<rect id="cta-caret" display="none" x="${LAND_X - FIELD.x + 62}" y="-27" width="4" height="54" rx="2" fill="${BLUE}"/>` +
        `<g id="cta-send"><circle r="33" fill="${BLUE}"/>` +
        `<path d="M0,15 L0,-14 M-13,-2 L0,-15 L13,-2" fill="none" stroke="${CREAM}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></g></g></g>` +
        `<text id="cta-fly" display="none" x="0" font-weight="800" fill="${BLUE}" stroke="${CREAM}" paint-order="stroke" stroke-linejoin="round">100</text>`);
    },
    frame(t, ctx) {
      for (const id in K.box) pop("bx-" + id, t, ...K.box[id]);
      tag(t);
      field(t);
      fly(t, ctx.pose);
    },
  };
})());
