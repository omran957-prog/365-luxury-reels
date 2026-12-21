/* Scene 5, before the water: the crown.  The camera slides from the 6 to the crown, which stands out from the case on
   its threaded tube; it turns down the threads as a knurled cylinder, seats with a jolt and a blue flash, and a blue
   line runs round the bezel from the crown and closes at 9 while the camera pulls back for the water.
   One effect of the film; the contract is at the top of src/film.js.

   The crown that moves is the drawing's own (#w-crown-knob and its grip lines w-knurl-0..17, inside #w), so the loupe's
   copy and the picture of the watch under water show the same crown.  This file writes nothing else inside #w.
   Its own ink (ids cr-: turn arrow, seat line, ring, seal line) lives in ctx.layers.watch, in watch units; that layer
   is not in the picture under water, so all of it is gone before the waterline reaches the bezel.
   Nothing is written on the crown.  The arrow and the lines are diagram ink in the label blue, not a test of anything.

   When the voice leaves too little time between the two cues (T.crownMacro false) the camera stays on the whole watch
   and the same things play there. */
FX.add((function () {
  "use strict";
  let F, C, S, T, $, lerp, prog, eio, eo, win, scr;
  function bind(ctx) { ({ F, C, S, T, $ } = ctx); ({ lerp, prog, eio, eo, win, scr } = ctx.h); }

  const BLUE = "#27488A", CREAM = "#F6F2E8";
  // the crown in the drawing (src/watch_svg.py, DIM): it reaches from X0 to X1, is R high either side of the axis,
  // and stands OUT further from the case when it is unscrewed
  const X0 = 19.25, X1 = 22.4, R = 3.15, OUT = 1.15;
  const NK = 18;                                              // grip lines round the knob, all alike, 20 degrees apart
  // How far the knob turns from open to home.  The film is 30 pictures a second and the lines are all alike: if the
  // knob turns more than half the way from one line to the next between two pictures, the eye joins each line to the
  // wrong neighbour and the knob seems to flicker or to turn backwards.  So it turns at most STEP of that spacing per
  // picture where it is fastest, and never more than TURNS_MAX; `turns` is worked out in init from the time there is.
  const TURNS_MAX = 2.25, STEP = 0.4, OUT_IN = 0.35, TIGHTEN = 2.2;
  const AIM = [20.6, 0];                                      // the point of the watch the close-up is about
  const MACRO = [610, 1090, 46];                              // where that point sits on the screen, and px per unit
  const RING = 19.15;                                         // the seal line: on the outer edge of the gold bezel
  const LEN = Math.PI * RING;                                 // half way round
  // The blue line has a cream edge that lifts it off the gold.  Where the line crosses the root of the crown that edge
  // would paint over the knob's outline, so the edge only begins clear of the crown, HALO0 radians round from 3 o'clock.
  const HALO0 = Math.asin((R + 0.45) / RING), HALO_LEN = RING * (Math.PI - HALO0);
  // the turn arrow: part of an ellipse beside the end of the knob, from its foot round the far side to the top
  // (it runs upward, the way the grip lines on the knob move while it is screwed home)
  const ARC = { cx: X1 + 1.5, rx: 1.5, ry: R - 0.3, a0: 90, a1: -68, n: 48 };

  const f3 = (v) => { const s = v.toFixed(3); return s === "-0.000" ? "0.000" : s; };
  const set = (el, name, v) => el.setAttribute(name, v);

  let ink, turn, turnP, turnH, seatL, pulse, seal, sealB, sealU;
  let knob, knurlG, knurl = null;                             // knurl: the 18 grip lines and their markup (the rest state)
  let arcLen = [], arcTotal = 0;                              // length of the arrow's arc up to each of its points
  let turns = 0, screwD = 1;                                  // turns from open to home; how long the screwing takes

  const arcPt = (deg) => { const a = (deg * Math.PI) / 180; return [ARC.cx + ARC.rx * Math.cos(a), ARC.ry * Math.sin(a)]; };
  // the angle on the arrow's ellipse that lies the fraction u of the arc's length from its start
  function arcAt(u) {
    const want = u * arcTotal;
    let i = 1;
    while (i < ARC.n && arcLen[i] < want) i++;
    const v = (want - arcLen[i - 1]) / (arcLen[i] - arcLen[i - 1] || 1);
    return lerp(ARC.a0, ARC.a1, (i - 1 + v) / ARC.n);
  }

  // how far out the crown is (0 home .. 1 fully unscrewed) at time t
  function open(t) {
    // it comes out while the camera is still at the 6, and stays out until it is screwed home
    const out = win(t, S.s5.t0 - 0.2, 1e9, OUT_IN, 0.1);
    const p = prog(t, T.screw0, screwD);
    const screw = 1 - Math.pow(1 - p, TIGHTEN);               // quick at first, slower as it tightens
    return (1 - screw) * out;
  }

  return {
    name: "crown",

    init(ctx) {
      bind(ctx);
      knob = $("w-crown-knob");
      // the fastest the crown moves: coming out (1 / OUT_IN a second) and at the start of the screwing (TIGHTEN / its length)
      screwD = Math.max(0.05, T.seat - T.screw0);             // (never nothing, whatever the voice does)
      const fastest = Math.max(1 / OUT_IN, TIGHTEN / screwD) / F.fps;
      turns = Math.min(TURNS_MAX, STEP / NK / fastest);
      knurlG = $("w-knurl");
      if ($("w-knurl-0")) {
        knurl = [];
        for (let i = 0; i < NK; i++) {
          const el = $("w-knurl-" + i);
          knurl.push({ el, rest: ["y1", "y2", "stroke-width", "opacity"].map((n) => [n, el.getAttribute(n)]) });
        }
      }
      let d = "";
      for (let i = 0; i <= ARC.n; i++) {
        const p = arcPt(lerp(ARC.a0, ARC.a1, i / ARC.n));
        if (i) { const q = arcPt(lerp(ARC.a0, ARC.a1, (i - 1) / ARC.n)); arcTotal += Math.hypot(p[0] - q[0], p[1] - q[1]); }
        arcLen.push(arcTotal);
        d += (i ? "L" : "M") + f3(p[0]) + "," + f3(p[1]);
      }
      // the two halves of the seal line: from the crown at 3 round by 6, and round by 12, to meet at 9
      // (round ends, so the halves overlap where they meet and leave no seam)
      const half = (sweep, a0) => `M${f3(RING * Math.cos(a0))},${f3((sweep ? 1 : -1) * RING * Math.sin(a0))} A${RING},${RING} 0 0 ${sweep} ${-RING},0`;
      const dash = (len) => `stroke-dasharray="${f3(len)} ${f3(len + 2)}" stroke-dashoffset="${f3(len)}"`;
      ctx.layers.watch.insertAdjacentHTML("beforeend",
        `<g id="cr-ink" display="none" fill="none" stroke-linecap="round" stroke-linejoin="round">` +
        `<g id="cr-seal">` +
        [1, 0].map((sw, i) => `<path id="cr-seal-u${i}" d="${half(sw, HALO0)}" stroke="${CREAM}" stroke-width="0.62" opacity="0.9" ${dash(HALO_LEN)}/>`).join("") +
        [1, 0].map((sw, i) => `<path id="cr-seal-b${i}" d="${half(sw, 0)}" stroke="${BLUE}" stroke-width="0.3" ${dash(LEN)}/>`).join("") +
        `</g>` +
        `<circle id="cr-pulse" cx="${X0}" cy="0" r="1" stroke="${BLUE}"/>` +
        `<line id="cr-seat" x1="${X0 + 0.02}" x2="${X0 + 0.02}" y1="${f3(-R - 0.5)}" y2="${f3(R + 0.5)}" stroke="${BLUE}" stroke-width="0.34"/>` +
        `<g id="cr-turn" stroke="${BLUE}" stroke-width="0.26">` +
        `<path id="cr-turn-p" d="${d}" stroke-dasharray="${f3(arcTotal)} ${f3(arcTotal + 2)}"/>` +
        `<path id="cr-turn-h" d="M-0.62,-0.5 L0,0 L-0.62,0.5"/></g>` +
        `</g>`);
      ink = $("cr-ink"); turn = $("cr-turn"); turnP = $("cr-turn-p"); turnH = $("cr-turn-h");
      seatL = $("cr-seat"); pulse = $("cr-pulse"); seal = $("cr-seal");
      sealB = ["cr-seal-b0", "cr-seal-b1"].map($); sealU = ["cr-seal-u0", "cr-seal-u1"].map($);
    },

    // The close-up.  It takes whatever camera comes in (the core's move from the 6 to the whole watch) and bends it
    // towards the crown, so the picture goes from the 6 to the crown in one move, and lets go again as the camera
    // pulls back into the water.
    pose(t, pose) {
      if (!T.crownMacro) return pose;
      const k = eio(prog(t, T.crownIn0, 0.7)) * (1 - eio(prog(t, T.crownBack0, T.crownBack1 - T.crownBack0)));
      if (k <= 0) return pose;
      let s = Math.exp(lerp(Math.log(pose[2]), Math.log(MACRO[2]), k));   // zoom blended in the logarithm
      const from = scr(pose, AIM[0], AIM[1]);
      const px = lerp(from[0], MACRO[0], k), py = lerp(from[1], MACRO[1], k);
      const a = (pose[3] * Math.PI) / 180, ca = Math.cos(a), sa = Math.sin(a);
      let cx = px - (AIM[0] * ca - AIM[1] * sa) * s, cy = py - (AIM[0] * sa + AIM[1] * ca) * s;
      const u = t - T.seat;
      if (u >= 0) {                                           // home: the picture is knocked towards the case and rings out
        const j = Math.exp(-10 * u);
        cx -= 11 * j * Math.cos(42 * u);
        s *= 1 + 0.02 * j * Math.cos(30 * u);
      }
      return [cx, cy, s, pose[3]];
    },

    frame(t) {
      // ---- the drawing's own crown: out along its tube, and the grip turning as it is screwed home
      const o = open(t);
      set(knob, "transform", `translate(${f3(OUT * o)},0)`);
      const phi = 2 * Math.PI * turns * o;
      if (!knurl) {
        // an older drawing without the 18 lines: its grip is one group that is slid along the knob
        if (knurlG) set(knurlG, "transform", `translate(0,${f3((o * 5.4) % 0.9)})`);
      } else if (phi === 0) {
        knurl.forEach((k) => k.rest.forEach(([n, v]) => set(k.el, n, v)));   // home: exactly as it is drawn
      } else {
        // a cylinder seen from the side: line i sits at the angle a round the axis; the half that faces us is seen,
        // crowded and thin toward the top and bottom edges, wide and strong in the middle
        for (let i = 0; i < NK; i++) {
          const a = phi + (i * 2 * Math.PI) / NK, c = Math.cos(a), el = knurl[i].el, y = f3(R * Math.sin(a));
          set(el, "y1", y); set(el, "y2", y);
          set(el, "stroke-width", f3(0.05 + 0.07 * Math.max(c, 0)));
          set(el, "opacity", c > 0.04 ? f3(0.25 + 0.75 * c) : "0");
        }
      }
      // (the thread on the tube needs nothing: the knob uncovers it as it moves out)

      // ---- the diagram ink
      if (t < T.crownIn0 || t > T.water0 + 0.4) { set(ink, "display", "none"); return; }
      set(ink, "display", "inline");
      // gone before the waterline reaches the bezel: this layer is not part of the picture under water
      const dry = 1 - prog(t, T.water0 + 0.12, 0.25);

      // the arrow that says "turning": drawn on from the foot with its head leading, gone when the crown is home
      const ta = win(t, T.screw0, T.seat + 0.05, 0.12, 0.15) * dry;
      if (ta <= 0) set(turn, "display", "none");
      else {
        const g = eo(prog(t, T.screw0, 0.35));
        const deg = arcAt(g), tip = arcPt(deg), r = (deg * Math.PI) / 180;
        const way = ARC.a1 > ARC.a0 ? 1 : -1;
        const dir = (Math.atan2(way * ARC.ry * Math.cos(r), -way * ARC.rx * Math.sin(r)) * 180) / Math.PI;   // the way the arc runs at its tip
        set(turn, "display", "inline");
        set(turn, "opacity", f3(ta));
        set(turn, "transform", `translate(${f3(OUT * o)},0)`);                                    // it stays beside the knob
        set(turnP, "stroke-dashoffset", f3(arcTotal * (1 - g)));
        set(turnH, "transform", `translate(${f3(tip[0])},${f3(tip[1])}) rotate(${f3(dir)})`);
        set(turnH, "opacity", f3(prog(g, 0.08, 0.2)));
      }

      const u = t - T.seat;
      // seated: the joint between crown and case lights up and dies away
      const sa = u >= 0 ? Math.exp(-2.2 * u) * dry : 0;
      if (sa <= 0) set(seatL, "display", "none");
      else { set(seatL, "display", "inline"); set(seatL, "opacity", f3(sa)); }
      // one ring leaves the crown
      const pv = prog(u, 0, 0.5);
      if (u < 0 || pv >= 1 || dry <= 0) set(pulse, "display", "none");
      else {
        set(pulse, "display", "inline");
        set(pulse, "r", f3(1 + 9 * eo(pv)));
        set(pulse, "stroke-width", f3(0.3 * (1 - pv) + 0.03));
        set(pulse, "opacity", f3(0.9 * (1 - pv) * dry));
      }
      // the seal line runs both ways round the bezel while the camera pulls back and closes at 9 with the whole
      // watch in the frame.  If the voice leaves less time, it still closes before it starts to fade.
      const closeD = Math.max(0.2, Math.min(T.crownBack1 - T.crownBack0, T.water0 + 0.12 - (T.seat + 0.05)));
      const run = eio(prog(u, 0.05, closeD));
      if (run <= 0 || dry <= 0) set(seal, "display", "none");
      else {
        set(seal, "display", "inline");
        set(seal, "opacity", f3(dry));
        const off = f3(LEN * (1 - run)), edge = LEN * run - RING * HALO0;     // how much of the cream edge is out
        sealB.forEach((p) => set(p, "stroke-dashoffset", off));
        sealU.forEach((p) => { set(p, "display", edge > 0 ? "inline" : "none"); set(p, "stroke-dashoffset", f3(HALO_LEN - Math.max(0, edge))); });
      }
    },
  };
})());
