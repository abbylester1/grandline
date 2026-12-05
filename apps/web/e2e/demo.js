// Drives the full mock-mode demo against a running API (GRANDLINE_DEV_AUTH=1) and web app. Usage: node e2e/demo.js [outdir]
const { chromium } = require("playwright");
const out = process.argv[2] || "docs/screens";
const BASE = process.env.WEB_URL || "http://localhost:3000";

async function login(page, name) {
  await page.goto(BASE + "/");
  await page.evaluate((n) => localStorage.setItem("grandline.dev.name", n), name);
}
(async () => {
  const browser = await chromium.launch();
  const mk = async (name) => { const ctx = await browser.newContext({ viewport: { width: 1360, height: 860 }, deviceScaleFactor: 1 }); const p = await ctx.newPage(); p.on("pageerror", (e) => console.log("PAGEERROR", name, e.message)); await login(p, name); return p; };
  const alice = await mk("alice"), bob = await mk("bob");
  await alice.goto(BASE + "/"); await alice.screenshot({ path: `${out}/01-landing.png` });
  for (const [p, n] of [[alice, "Red Tide"], [bob, "Iron Gale"]]) {
    await p.goto(BASE + "/crew/new"); await p.fill("input[maxlength='60']", n); await p.click("text=Launch crew"); await p.waitForURL("**/captain");
  }
  await alice.goto(BASE + "/lobby"); await alice.getByLabel("Duration (seconds)").fill("14"); await alice.getByRole("button", { name: "Create", exact: true }).click(); await alice.waitForURL("**/arena/*");
  const url = alice.url(); const id = url.split("/").pop(); console.log("battle", id);
  await alice.goto(BASE + "/lobby"); await alice.screenshot({ path: `${out}/02-lobby.png` });
  for (const [p, n] of [[alice, "Red Tide"], [bob, "Iron Gale"]]) {
    await p.goto(BASE + "/lobby");
    await p.locator(`select[aria-label='Join battle ${id}']`).selectOption({ label: n }); await p.waitForURL("**/arena/*");
  }
  await alice.goto(url); await alice.getByRole("button", { name: "Start", exact: true }).click(); await alice.waitForTimeout(500);
  for (let i = 0; i < 5; i++) { await alice.getByRole("button", { name: "Run round" }).click(); await alice.waitForTimeout(700); }
  await alice.waitForTimeout(2500); await alice.screenshot({ path: `${out}/03-arena.png` });
  await alice.getByRole("tab", { name: /Trade history/ }).click(); await alice.screenshot({ path: `${out}/04-trades.png` });
  await alice.getByRole("tab", { name: /Risk events/ }).click(); await alice.screenshot({ path: `${out}/05-risk.png` });
  await alice.waitForTimeout(12000); await alice.getByRole("button", { name: "End", exact: true }).click(); await alice.waitForTimeout(2500);
  await alice.getByRole("button", { name: "Settle" }).click(); await alice.waitForTimeout(1500);
  await alice.goto(`${BASE}/bounty/${id}`); await alice.waitForSelector("svg#poster"); await alice.waitForTimeout(500);
  await alice.screenshot({ path: `${out}/06-bounty.png` });
  const [dl] = await Promise.all([alice.waitForEvent("download"), alice.click("text=Download PNG")]);
  await dl.saveAs(`${out}/poster.png`); console.log("download", dl.suggestedFilename());
  await alice.goto(BASE + "/captain"); await alice.waitForTimeout(800); await alice.screenshot({ path: `${out}/07-captain.png` });
  await browser.close();
})().catch((e) => { console.error("FAIL", e.message); process.exit(1); });
