// Serve the repository on 127.0.0.1, open index.html in headless Chrome, click every button
// and report the AudioContext state and any page errors.
//
//   node demo_check.mjs [--channel chrome|msedge]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { extname, join, resolve, sep } from "node:path";

const root = resolve(fileURLToPath(new URL("../..", import.meta.url)));
const { values } = parseArgs({
  options: { channel: { type: "string", default: "chrome" }, help: { type: "boolean", short: "h" } },
});
if (values.help) {
  console.log("usage: node demo_check.mjs [--channel chrome|msedge]");
  process.exit(0);
}

const { chromium } = await import("playwright-core").catch(() => {
  console.error("playwright-core is missing: run `npm install` in this folder");
  process.exit(2);
});

const types = { ".html": "text/html", ".mjs": "text/javascript", ".json": "application/json" };
const server = createServer(async (request, response) => {
  const file = join(root, decodeURIComponent(new URL(request.url, "http://x").pathname));
  try {
    if (!file.startsWith(root + sep) || !types[extname(file)]) throw new Error("not served");
    const body = await readFile(file);
    response.writeHead(200, { "Content-Type": types[extname(file)] });
    response.end(body);
  } catch {
    response.writeHead(404);
    response.end();
  }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));

let browser;
let ok = false;
try {
  browser = await chromium.launch({ channel: values.channel, headless: true, args: ["--mute-audio"] });
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  // The early call runs from the page itself: page.evaluate counts as a user gesture.
  let report;
  const early = new Promise((done, fail) => {
    report = done;
    setTimeout(() => fail(new Error("the early play() check did not report")), 15000).unref();
  });
  await page.exposeFunction("reportEarly", (value) => report(value));
  await page.addInitScript(() => {
    addEventListener("DOMContentLoaded", async () => {
      const { createUiPlayer } = await import("/scripts/webaudio/ui-sounds.mjs");
      const spec = await (await fetch("/templates/ui-sounds.json")).json();
      const player = createUiPlayer(spec);
      window.probe = () => player.play("hover");
      window.reportEarly(player.play("hover") === null && player.context === null);
    });
  });
  await page.goto(`http://127.0.0.1:${server.address().port}/examples/intermediate/index.html`);
  const dropped = await early;
  await page.waitForSelector("#buttons button");
  const buttons = await page.locator("#buttons button").all();
  for (const button of buttons) await button.click();
  await page.locator("#mute").check();
  const playsAfter = typeof (await page.evaluate(() => window.probe())) === "number";
  const status = await page.locator("#status").textContent();
  console.log(JSON.stringify({ buttons: buttons.length, lastStatus: status, droppedBeforeGesture: dropped, playsAfterGesture: playsAfter, errors }));
  ok = buttons.length > 0 && dropped && playsAfter && errors.length === 0;
} finally {
  await browser?.close();
  server.close();
}
process.exit(ok ? 0 : 1);
