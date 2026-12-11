#!/usr/bin/env node
// Open a resort's snow report in a headless browser and print the snow figures it
// displays, as JSON: {"total": <season total, in>, "base": <base depth, in>}.
// Used for Winter Park and Steamboat, whose pages fill these in after loading.
//
// Usage: read_rendered.js <url>
// Set PW_CHANNEL=chrome to use an installed Google Chrome with playwright-core.
let pw;
try { pw = require("playwright"); } catch (e) { pw = require("playwright-core"); }

(async () => {
  const opts = {};
  if (process.env.PW_CHANNEL) opts.channel = process.env.PW_CHANNEL;
  if (process.env.HTTPS_PROXY) opts.proxy = { server: process.env.HTTPS_PROXY };
  const browser = await pw.chromium.launch(opts);
  try {
    const ctx = await browser.newContext({
      userAgent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
      viewport: { width: 1280, height: 2000 },
    });
    const page = await ctx.newPage();
    await page.goto(process.argv[2], { waitUntil: "domcontentloaded", timeout: 60000 });
    await page.waitForFunction(() => /season total:\s*[\d.]+/i.test(document.body.innerText), null, { timeout: 40000 });
    const text = await page.evaluate(() => document.body.innerText);
    const total = /season total:\s*([\d.]+)/i.exec(text);
    const base = /([\d.]+)\s*\n\s*IN\s*\n\s*CM\s*\n+\s*[A-Z \-]*BASE/.exec(text);
    console.log(JSON.stringify({ total: total ? Number(total[1]) : null, base: base ? Number(base[1]) : null }));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(String(e && e.message || e).slice(0, 300)); process.exit(1); });
