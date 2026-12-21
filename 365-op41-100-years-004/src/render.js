/* Draws the film frame by frame in a headless browser.

     node src/render.js                      the whole film  -> build/picture.mp4 (silent; tools/mix.py adds the voice)
     node src/render.js --still 2.3 out.png  one frame
     node src/render.js --sheet              one still per scene -> previews/
     node src/render.js --page build/film_x.html --still 2.3 out.png    the same from another page
     node src/render.js --allow-svg-water    render the whole film although the water is not the WebGL one
     node src/render.js --scale 0.5          half size (an animatic)
     node src/render.js --allow-swiss-print  render the whole film although SWISS MADE is drawn as the dial's own print

   On this watch SWISS MADE is not on the dial.  The film shows those words only as paper flaps laid over the dial,
   under the label THE USUAL DIAL; the dial's own second text, #w-six-swiss, must stay invisible on every frame.
   Every frame drawn is checked for that: a still or a sheet prints a warning, the whole film stops at the first such frame.

   Frames go straight into FFmpeg; nothing but the result is written to disk. */
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

const ROOT = path.dirname(__dirname);
const arg = (name, dflt) => { const i = process.argv.indexOf(name); return i < 0 ? dflt : process.argv[i + 1]; };
const has = (name) => process.argv.includes(name);
const PAGE = "file://" + path.resolve(arg("--page", path.join(ROOT, "build", "film.html")));

(async () => {
  const scale = parseFloat(arg("--scale", "1"));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: scale });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  await page.goto(PAGE);
  const info = await page.evaluate(() => window.initFilm());
  console.log(`water: ${info.water}`);
  const stage = page.locator("#stage");
  // draws time t; answers with the label of that moment if SWISS MADE is then visible as the dial's own print, else null
  const seekTo = (t) => page.evaluate((x) => {
    window.seek(x);
    const el = document.getElementById("w-six-swiss");
    if (!el) return null;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || !(parseFloat(cs.opacity) > 0)) return null;
    const lab = document.getElementById("label");
    return `label "${lab ? lab.textContent : ""}"`;
  }, t);
  const swissPrint = [];                                      // [t, label] of every frame drawn with that print visible
  const shot = async (t, opts) => { const bad = await seekTo(t); if (bad) swissPrint.push([t, bad]); return stage.screenshot(opts); };
  const swissMessage = () => `SWISS MADE is drawn as the dial's own print (#w-six-swiss is visible) at t = ${swissPrint[0][0].toFixed(3)} s, ${swissPrint[0][1]}` +
    (swissPrint.length > 1 ? `, and on ${swissPrint.length - 1} more of the frames drawn` : "") + ".\n" +
    "Those words are not on this watch: they may only be the paper flaps of src/fx/20_six.js, which keeps #w-six-swiss at opacity 0.";

  if (has("--still")) {
    const i = process.argv.indexOf("--still");
    await shot(parseFloat(process.argv[i + 1]), { path: process.argv[i + 2] });
  } else if (has("--layout")) {
    // where every piece of text sits while it is visible, for the safe-area check
    const seen = {};
    for (let t = 0; t < info.duration; t += 0.1) {
      await page.evaluate((x) => window.seek(x), t);
      const boxes = await page.evaluate(() => {
        const out = [];
        const vis = (el) => { let o = 1; for (let e = el; e && e.id !== "stage"; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
        document.querySelectorAll("#art text, .w, #label, #handle, #logo").forEach((el, i) => {
          if (el.closest("#watch") || vis(el) < 0.5) return;
          const b = el.getBoundingClientRect();
          if (b.width > 0) out.push({ key: (el.id || el.tagName + i) + "|" + (el.textContent || "logo").trim(), x0: b.left, y0: b.top, x1: b.right, y1: b.bottom });
        });
        return out;
      });
      for (const b of boxes) {
        const s = seen[b.key] || (seen[b.key] = { text: b.key.split("|")[1], x0: 1e9, y0: 1e9, x1: -1e9, y1: -1e9 });
        s.x0 = Math.round(Math.min(s.x0, b.x0)); s.y0 = Math.round(Math.min(s.y0, b.y0));
        s.x1 = Math.round(Math.max(s.x1, b.x1)); s.y1 = Math.round(Math.max(s.y1, b.y1));
      }
    }
    fs.writeFileSync(path.join(ROOT, "build", "layout.json"), JSON.stringify(Object.values(seen), null, 1));
    console.log("wrote build/layout.json ", Object.keys(seen).length, "text boxes");
  } else if (has("--sheet")) {
    const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "build", "timeline.json"), "utf8"));
    const dir = arg("--out", path.join(ROOT, "previews"));
    fs.mkdirSync(dir, { recursive: true });
    for (const sc of tl.scenes) {
      const t = sc.t1 - 0.35;
      await shot(t, { path: path.join(dir, `scene_${sc.id}.png`) });
      console.log(sc.id, t.toFixed(2));
    }
    await shot(tl.duration - 0.2, { path: path.join(dir, "scene_end.png") });
  } else {
    // the whole film: the water must be the WebGL one, the SVG water is only the fallback and looks different
    if (info.water !== "gl" && !has("--allow-svg-water")) {
      console.error(`NOT RENDERED: the water is "${info.water}", not "gl" (WebGL2 did not come up, or the water effect is not in this page).\n` +
        "The whole film is only rendered with the WebGL water.  To render it anyway: node src/render.js --allow-svg-water");
      await browser.close();
      process.exit(1);
    }
    const out = arg("--out", path.join(ROOT, "build", "picture.mp4"));
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const n = Math.round(info.duration * info.fps);
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(info.fps), "-c:v", "mjpeg", "-i", "-",
      "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
      "-colorspace", "bt709", "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
    const done = new Promise((res, rej) => ff.on("close", (c) => (c === 0 ? res() : rej(new Error("ffmpeg " + c)))));
    const t0 = Date.now();
    for (let f = 0; f < n; f++) {
      const buf = await shot(f / info.fps, { type: "jpeg", quality: 97 });
      if (swissPrint.length && !has("--allow-swiss-print")) {
        // the film is not made with that print in it: stop here and leave no half-written file behind
        ff.stdin.destroy();
        ff.kill("SIGKILL");
        await done.catch(() => {});
        fs.rmSync(out, { force: true });
        console.error("NOT RENDERED: " + swissMessage() + "\nTo render it anyway (a working copy, not for showing): node src/render.js --allow-swiss-print");
        await browser.close();
        process.exit(1);
      }
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
      if (f % 60 === 0) console.log(`frame ${f}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    }
    ff.stdin.end();
    await done;
    console.log(`wrote ${path.relative(ROOT, out)}  ${n} frames  ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
  await browser.close();
  if (swissPrint.length) console.error("WARNING: " + swissMessage());
  if (errors.length) { console.error("PAGE ERRORS:\n" + errors.join("\n")); process.exit(1); }
})();
