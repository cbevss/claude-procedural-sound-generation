// Render every sound in a UI spec through Web Audio's OfflineAudioContext in headless Chrome.
//
//   npm install
//   node render_offline.mjs --out out/web [--spec path.json] [--channel chrome|msedge]
import { createServer } from "node:http";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { join, resolve } from "node:path";

const here = fileURLToPath(new URL(".", import.meta.url));
const root = resolve(here, "..", "..");

const { values } = parseArgs({
  options: {
    out: { type: "string", default: join(here, "out", "web") },
    spec: { type: "string", default: join(root, "templates", "ui-sounds.json") },
    channel: { type: "string", default: "chrome" },
    help: { type: "boolean", short: "h", default: false },
  },
});

if (values.help) {
  console.log("usage: node render_offline.mjs [--out DIR] [--spec FILE] [--channel chrome|msedge]");
  process.exit(0);
}

/** Mono 32-bit float WAV, so nothing is lost before the comparison. */
function wavFloat32(samples, sampleRate) {
  const header = Buffer.alloc(44);
  const bytes = samples.length * 4;
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + bytes, 4);
  header.write("WAVEfmt ", 8);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(3, 20); // IEEE float
  header.writeUInt16LE(1, 22);
  header.writeUInt32LE(sampleRate, 24);
  header.writeUInt32LE(sampleRate * 4, 28);
  header.writeUInt16LE(4, 32);
  header.writeUInt16LE(32, 34);
  header.write("data", 36);
  header.writeUInt32LE(bytes, 40);
  return Buffer.concat([header, Buffer.from(Float32Array.from(samples).buffer)]);
}

const { chromium } = await import("playwright-core").catch(() => {
  console.error("playwright-core is missing: run `npm install` in this folder");
  process.exit(2);
});

const spec = JSON.parse(await readFile(values.spec, "utf-8"));
const moduleSource = await readFile(join(root, "scripts", "webaudio", "ui-sounds.mjs"), "utf-8");

const server = createServer((request, response) => {
  const isModule = request.url === "/ui-sounds.mjs";
  response.writeHead(200, { "Content-Type": isModule ? "text/javascript" : "text/html" });
  response.end(isModule ? moduleSource : "<!doctype html><title>offline render</title>");
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));

let browser;
try {
  browser = await chromium.launch({ channel: values.channel, headless: true });
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const rendered = await page.evaluate(async (data) => {
    const ui = await import("/ui-sounds.mjs");
    const out = {};
    for (const name of Object.keys(data.sounds)) {
      const length = Math.round(ui.soundDuration(data, name) * data.sample_rate);
      const ctx = new OfflineAudioContext(1, length, data.sample_rate);
      ui.scheduleSound(ctx, data, name, 0, ctx.destination);
      const buffer = await ctx.startRendering();
      out[name] = Array.from(buffer.getChannelData(0));
    }
    return out;
  }, spec);
  await mkdir(values.out, { recursive: true });
  for (const [name, samples] of Object.entries(rendered)) {
    await writeFile(join(values.out, `ui_${name}.wav`), wavFloat32(samples, spec.sample_rate));
  }
  console.log(`rendered ${Object.keys(rendered).length} sounds with ${values.channel} ${browser.version()}`);
} finally {
  await browser?.close();
  server.close();
}
