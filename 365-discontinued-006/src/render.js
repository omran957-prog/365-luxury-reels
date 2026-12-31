/* Draws the film frame by frame in a headless browser and hands the frames to FFmpeg.
     node src/render.js                          the whole film, in parallel parts -> build/picture.mp4 (silent)
     node src/render.js --stills 0,2.5,4 DIR     single frames                     */
const { chromium } = require("playwright"), { spawn, execFileSync } = require("child_process"), path = require("path"), fs = require("fs");
const ROOT = path.dirname(__dirname), PAGE = "file://" + path.join(ROOT, "build", "film.html"), JOBS = 3;
async function open(browser, errors) {
  const p = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on("pageerror", (e) => errors.push(String(e)));
  await p.goto(PAGE); p.info = await p.evaluate(() => window.initFilm()); return p;
}
(async () => {
  const errors = [], browser = await chromium.launch(), i = process.argv.indexOf("--stills");
  if (i > 0) {
    const p = await open(browser, errors), dir = process.argv[i + 2]; fs.mkdirSync(dir, { recursive: true });
    for (const t of process.argv[i + 1].split(",")) { await p.evaluate((x) => window.seek(x), +t); await p.screenshot({ path: path.join(dir, `t${(+t).toFixed(2)}.png`) }); }
  } else {
    const parts = [], t0 = Date.now();
    await Promise.all([...Array(JOBS).keys()].map(async (j) => {
      const p = await open(browser, errors), n = Math.round(p.info.duration * p.info.fps), a = Math.round((j * n) / JOBS), b = Math.round(((j + 1) * n) / JOBS);
      const out = path.join(ROOT, "build", `part${j}.mp4`); parts[j] = out;
      const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(p.info.fps), "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-threads", "2", "-vf", "scale=in_range=pc:out_range=tv",
        "-pix_fmt", "yuv420p", "-color_range", "tv", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", out], { stdio: ["pipe", "inherit", "inherit"] });
      const done = new Promise((res, rej) => ff.on("close", (c) => (c === 0 ? res() : rej(new Error("ffmpeg " + c)))));
      for (let f = a; f < b; f++) {
        await p.evaluate((x) => window.seek(x), f / p.info.fps);
        if (!ff.stdin.write(await p.screenshot({ type: "jpeg", quality: 97 }))) await new Promise((r) => ff.stdin.once("drain", r));
      }
      ff.stdin.end(); await done;
    }));
    const list = path.join(ROOT, "build", "parts.txt"); fs.writeFileSync(list, parts.map((x) => `file '${x}'`).join("\n"));
    execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", list, "-c", "copy", "-movflags", "+faststart", path.join(ROOT, "build", "picture.mp4")]);
    console.log(`wrote build/picture.mp4 in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
  await browser.close();
  if (errors.length) { console.error("PAGE ERRORS:\n" + errors.join("\n")); process.exit(1); }
})();
