/* Draws the film frame by frame in a headless browser.

     node src/render.js                      the whole film  -> build/picture.mp4 (silent; tools/mix.py adds the voice)
     node src/render.js --still 2.3 out.png  one frame
     node src/render.js --sheet              one still per scene -> previews/
     node src/render.js --page build/film_x.html --still 2.3 out.png    the same from another page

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
  const stage = page.locator("#stage");
  const shot = async (t, opts) => { await page.evaluate((x) => window.seek(x), t); return stage.screenshot(opts); };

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
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
      if (f % 60 === 0) console.log(`frame ${f}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    }
    ff.stdin.end();
    await done;
    console.log(`wrote ${path.relative(ROOT, out)}  ${n} frames  ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
  await browser.close();
  if (errors.length) { console.error("PAGE ERRORS:\n" + errors.join("\n")); process.exit(1); }
})();
