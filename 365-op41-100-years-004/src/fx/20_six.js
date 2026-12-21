/* The words at 6 o'clock.

   The dial's own print there is 100 YEARS, and this file never hides or replaces it (it only swells once, as it
   lands).  SWISS MADE, which is on the usual dial and NOT on this watch, exists only as ten small paper flaps (cream
   paper, blue ink) that fall over the print on the word "Swiss" and are lifted off again, left to right, the last one
   on the word "hundred".  The dial's second text, #w-six-swiss, is taken out of the picture on every frame.

   What happens, in order:
     run 1   the flaps fall, one after the other, hinged at their top edge          T.flip1_0 .. T.flip1_land
     punch   the camera goes in 1.7x on the words (pose hook)                       T.flip2_0 - 0.3 .. S.s4.t1 + 0.18
     run 2   the flaps fold up and are gone; the print under each lights up once    T.flip2_0 .. T.flip2_land
     landing a jolt, two rings, the print pulses once, and the light goes once round the sunray dial

   Flaps and rings are in ctx.layers.watch (watch units), so they are neither in the loupe's copy of the watch nor in the
   water: they exist only inside [T.flip1_0, T.flip2_land].  Outside its windows this file leaves what it writes inside
   #w as the drawing has it at rest (the text of w-six-100, w-six-hi, w-sunray-a, w-sunray-b, w-dial-hot); the only
   standing changes are display="none" on w-six-swiss and opacity="1" on w-six-100.
   One effect of the film; the contract is at the top of src/film.js.  Every time comes from ctx.T, C and S. */
FX.add((function () {
  "use strict";
  let C, S, T, $, clamp, lerp, prog, eio, eo, win, rad, scr;
  function bind(ctx) { ({ C, S, T, $ } = ctx); ({ clamp, lerp, prog, eio, eo, win, rad, scr } = ctx.h); }

  const WORDS = "SWISS MADE";                                 // one glyph per flap; the sixth flap is blank
  // a flap is 0.47 wide and its ink outline 0.03, so at a pitch of 0.50 the outlines of neighbours meet: the strip is
  // 5.0 x 1.0 without a gap, and nothing of the print (4.9 wide) shows between the flaps
  const N = WORDS.length, PITCH = 0.50, PW = 0.47, Y0 = 13.50, PH = 1.00, BASE = 14.22, SIZE = 0.60;
  const X = (i) => -PITCH * (N - 1) / 2 + PITCH * i;          // the middle of flap i, watch units
  const PAPER = "#F7F2EB", INK = "#151914", BLUE = "#27488A";
  const MID = 14.0;                                           // the middle of the words: rings and pulse start here
  const FOCUS = [0, 12.6], AIM = [540, 1000], PUNCH = 0.72;   // the punch-in: this watch point goes to this place on the page
  const HOT_R = 5.9, HOT_A = 315, HOT_REST = "-4.17";         // the pool of light on the dial: distance and angle at rest

  let run1, run2, turn;                                       // the two runs of the flaps and the turn of the light
  let tiles, shades, flashes, hasSunray;
  let printText = null, printRest = null;                     // the <text> of the dial's 100 YEARS and its numbers at rest

  function times() {
    // run 1: the last flap is down at T.flip1_land
    const d1 = Math.min(0.16, Math.max(0.02, T.flip1_land - T.flip1_0));
    run1 = { t0: T.flip1_0, d: d1, stag: Math.max(0, (T.flip1_land - T.flip1_0 - d1) / (N - 1)) };
    // run 2: the last flap is gone at T.flip2_land.  When the voice leaves little time (the core clamps T.flip2_0),
    // the flaps follow each other more closely, and below 0.02 s apart each one also lifts faster
    const room = Math.max(0.02, T.flip2_land - T.flip2_0);
    let d2 = 0.22, stag = (room - d2) / (N - 1);
    if (stag < 0.02) { d2 = Math.min(0.14, room); stag = Math.max(0, (room - d2) / (N - 1)); }
    run2 = { t0: T.flip2_0, d: d2, stag };
    // one turn of the light as the words land; it is back at rest before the water needs the dial
    const t0 = T.flip2_land - 0.25;
    turn = { t0, d: clamp(S.s5.t0 + 0.2 - t0, 0.8, 1.5) };
  }

  const show = (el, on) => { if (on) el.removeAttribute("display"); else el.setAttribute("display", "none"); };

  // The print grows and shrinks about the middle of the words (0, MID) by the factor k.  It is done on the text's own
  // numbers (size, width, baseline, outline), which is the same picture as a scale on its group.  A transform or an
  // opacity below 1 on the GROUP of this text makes Chromium draw the whole frame a fraction of a pixel differently
  // for as long as it is there (seen in the edges of the watch and of the logo), so the group is left alone.
  function pulse(k) {
    if (!printText) return;
    if (k === 1) { for (const a in printRest) printText.setAttribute(a, printRest[a].str); return; }
    printText.setAttribute("font-size", (printRest["font-size"].num * k).toFixed(5));
    printText.setAttribute("textLength", (printRest.textLength.num * k).toFixed(5));
    printText.setAttribute("stroke-width", (printRest["stroke-width"].num * k).toFixed(5));
    printText.setAttribute("x", (printRest.x.num * k).toFixed(5));
    printText.setAttribute("y", (MID + (printRest.y.num - MID) * k).toFixed(5));
  }

  return {
    name: "six",
    init(ctx) {
      bind(ctx);
      times();
      const x0 = -PW / 2;
      const plate = (extra) => `x="${x0}" y="${Y0}" width="${PW}" height="${PH}" rx="0.05" ${extra}`;
      ctx.layers.defs.insertAdjacentHTML("beforeend",
        `<clipPath id="f6-clip"><rect x="${x0}" y="${Y0}" width="${PW}" height="${PH}" rx="0.05"/></clipPath>`);
      let flaps = "", fl = "";
      for (let i = 0; i < N; i++) {
        const ch = WORDS[i] === " " ? "" : WORDS[i];
        flaps += `<g id="f6-t${i}" display="none">` +
          `<rect x="${x0 + 0.05}" y="${Y0 + 0.07}" width="${PW}" height="${PH}" rx="0.05" fill="${INK}" opacity="0.25"/>` +
          `<rect ${plate(`fill="${PAPER}" stroke="${INK}" stroke-width="0.03"`)}/>` +
          `<g clip-path="url(#f6-clip)"><text x="0" y="${BASE}" text-anchor="middle" font-family="JetBrains Mono" font-weight="700" ` +
          `font-size="${SIZE}" fill="${BLUE}">${ch}</text></g>` +
          `<rect id="f6-s${i}" ${plate('fill="#000000" opacity="0"')}/></g>`;
        fl += `<rect id="f6-f${i}" x="${(X(i) + x0).toFixed(3)}" y="${Y0}" width="${PW}" height="${PH}" rx="0.05" fill="#FFFFFF" display="none"/>`;
      }
      ctx.layers.watch.insertAdjacentHTML("beforeend",
        `<g id="f6-flash" display="none">${fl}</g>` +
        `<g id="f6" display="none">${flaps}</g>` +
        `<circle id="f6-ring1" cx="0" cy="${MID}" r="1" fill="none" stroke="#FFFFFF" display="none"/>` +
        `<circle id="f6-ring2" cx="0" cy="${MID}" r="1" fill="none" stroke="${BLUE}" display="none"/>`);
      tiles = []; shades = []; flashes = [];
      for (let i = 0; i < N; i++) { tiles.push($("f6-t" + i)); shades.push($("f6-s" + i)); flashes.push($("f6-f" + i)); }
      hasSunray = !!($("w-sunray-a") && $("w-sunray-b") && $("w-dial-hot"));
      // the dial's own print, as the watch drawing has it: read once, written back unchanged whenever it does not pulse
      printText = $("w-six-100").querySelector("text");
      if (printText) {
        printRest = {};
        for (const a of ["font-size", "textLength", "stroke-width", "x", "y"]) {
          const str = printText.getAttribute(a), num = parseFloat(str);
          if (str === null || !isFinite(num)) { printText = null; break; }   // not the text this file knows: no pulse
          printRest[a] = { str, num };
        }
      }
      // The usual words are never this dial's print.  Not only transparent but out of the picture: left in at opacity 0,
      // this text too makes Chromium draw the close-ups the other way (see pulse above).
      $("w-six-swiss").setAttribute("opacity", 0);
      $("w-six-swiss").setAttribute("display", "none");
    },

    // the camera goes in on the words while the flaps are lifted, and jolts when the last one is gone
    pose(t, pose) {
      const out = 1 - eio(prog(t, S.s4.t1 - 0.12, 0.3));
      const k = eio(prog(t, run2.t0 - 0.3, 0.75)) * out;
      if (k <= 0) return pose;
      let s = pose[2] * (1 + PUNCH * k);
      const from = scr(pose, FOCUS[0], FOCUS[1]);
      let tx = lerp(from[0], AIM[0], k), ty = lerp(from[1], AIM[1], k);
      const u = t - T.flip2_land;
      if (u >= 0) {
        const j = Math.exp(-9 * u) * out;
        s *= 1 + 0.035 * j * Math.cos(34 * u);
        tx += 5 * j * Math.sin(61 * u);
        ty += 9 * j * Math.sin(47 * u + 1);
      }
      // the pose that puts FOCUS at (tx, ty) at this scale and tilt
      const a = rad(pose[3]), c = Math.cos(a), sn = Math.sin(a);
      return [tx - (FOCUS[0] * c - FOCUS[1] * sn) * s, ty - (FOCUS[0] * sn + FOCUS[1] * c) * s, s, pose[3]];
    },

    frame(t) {
      // ---- the dial's own print: 100 YEARS, always; the usual words never
      const swiss = $("w-six-swiss"), print = $("w-six-100");
      swiss.setAttribute("opacity", 0);
      swiss.setAttribute("display", "none");
      print.setAttribute("opacity", 1);
      print.removeAttribute("transform");

      // ---- the paper flaps
      const flapsOn = t >= run1.t0 && t < T.flip2_land;
      show($("f6"), flapsOn);
      if (flapsOn) {
        for (let i = 0; i < N; i++) {
          // falling: faster and faster, with a small give as it lands
          const p1 = clamp((t - (run1.t0 + run1.stag * i)) / run1.d);
          const q = Math.pow(p1, 1.5);
          const down = q + 0.10 * Math.sin(Math.PI * q) * (1 - q);
          // lifting: it folds up to its top edge and is gone
          const p2 = clamp((t - (run2.t0 + run2.stag * i)) / run2.d);
          const s = down * (1 - Math.pow(p2, 1.6));
          const on = p1 > 0 && p2 < 1 && s > 0.004;
          show(tiles[i], on);
          if (!on) continue;
          tiles[i].setAttribute("transform", `translate(${X(i).toFixed(3)},${Y0}) scale(1,${s.toFixed(4)}) translate(0,${-Y0})`);
          shades[i].setAttribute("opacity", (0.45 * (1 - s)).toFixed(3));
        }
      }
      // ---- as each flap goes, the print it uncovered lights up once
      const first = run2.t0 + run2.d, flashOn = t >= first && t < T.flip2_land + 0.4;
      show($("f6-flash"), flashOn);
      if (flashOn) {
        for (let i = 0; i < N; i++) {
          const a = t - (first + run2.stag * i);
          const o = a >= 0 ? 0.5 * Math.exp(-10 * a) * (1 - prog(a, 0.25, 0.15)) : 0;
          show(flashes[i], o > 0.002);
          if (o > 0.002) flashes[i].setAttribute("opacity", o.toFixed(3));
        }
      }

      // ---- the landing: two rings from the words, and the print pulses once
      const u = t - T.flip2_land;
      const ring = (el, late, r1, wid, thin, o) => {
        const v = prog(u, late, 0.55), on = u >= late && v < 1;
        show(el, on);
        if (!on) return;
        el.setAttribute("r", (0.8 + (r1 - 0.8) * eo(v)).toFixed(3));
        el.setAttribute("stroke-width", (wid * (1 - thin * v)).toFixed(4));
        el.setAttribute("opacity", (o * (1 - v)).toFixed(3));
      };
      ring($("f6-ring1"), 0, 9.5, 0.2, 1, 0.85);
      ring($("f6-ring2"), 0.07, 7.0, 0.12, 0.8, 0.8);
      // the pulse rings out and is over 1.6 s after the landing: from then on the print has the drawing's own numbers again
      const beat = u >= 0 ? 0.10 * Math.exp(-3.2 * u) * Math.cos(15 * u) * (1 - prog(u, 1.2, 0.4)) : 0;
      pulse(Math.abs(beat) > 0.0002 ? 1 + beat : 1);
      // the white ring round the words, from "usually" to the end of the scene of the hundred
      $("w-six-hi").setAttribute("opacity", (win(t, C.usual - 0.1, S.s4.t1, 0.25, 0.3) * (0.75 + 0.25 * Math.sin(t * 6.5))).toFixed(3));

      // ---- the light goes once round the dial as the words land (the fans and the pool of light come from the watch drawing)
      if (hasSunray) {
        const a = $("w-sunray-a"), b = $("w-sunray-b"), hot = $("w-dial-hot");
        const uu = prog(t, turn.t0, turn.d);
        if (uu > 0 && uu < 1) {
          const delta = 360 * eio(uu);
          a.setAttribute("transform", `rotate(${delta.toFixed(3)})`);
          b.setAttribute("transform", `rotate(${(delta + 14 * Math.sin(Math.PI * uu)).toFixed(3)})`);
          hot.setAttribute("cx", (HOT_R * Math.sin(rad(HOT_A + delta))).toFixed(3));
          hot.setAttribute("cy", (-HOT_R * Math.cos(rad(HOT_A + delta))).toFixed(3));
        } else {                                              // at rest: exactly the drawing, for the loupe's copy and the water
          a.removeAttribute("transform"); b.removeAttribute("transform");
          hot.setAttribute("cx", HOT_REST); hot.setAttribute("cy", HOT_REST);
        }
      }
    },
  };
})());
