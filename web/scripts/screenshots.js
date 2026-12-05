/* eslint-disable @typescript-eslint/no-unused-expressions -- the Playwright tool runs this file as one bare function expression */
// Screenshots of every page and state at desktop (1440 px) and phone (390 px) width:
//   /            hero (clip paused), example report, whole page
//   /analyze     empty, error, video chosen, result (top and whole page)
//   /compare     empty, both edits chosen, result
//   /research, /about, /model-card (whole pages), and the phone menu open
// Run through the Playwright MCP tool (browser_run_code with this file). Before running, set OUT, URL and
// VIDS below: the output folder, the site, and a folder with two MADE-UP clips, editA.mp4 and editB.mp4
// (never dataset videos). The API the site points at (mock or real) must be running.
//
// Why settle() instead of a fixed wait: animations (score count-up, bars growing, the timeline sweep)
// take different times. settle() waits until fonts are loaded, no CSS/Web animation is running and the
// inline transforms/opacities on screen stopped changing.
async (page) => {
  const OUT = "/private/tmp/screens";
  const VIDS = "/Users/manansharma/projects/virallens/.playwright-mcp";
  const URL = "http://localhost:3000";
  const log = [];

  const settle = async (maxMs = 8000) => {
    const t0 = Date.now();
    await page.evaluate(() => document.fonts.ready);
    let last = "";
    let same = 0;
    while (Date.now() - t0 < maxMs) {
      const state = await page.evaluate(() => {
        const running = document
          .getAnimations()
          .some((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity);
        const sig = [...document.querySelectorAll("[style*=transform], [style*=opacity], .num")]
          .filter((el) => {
            const r = el.getBoundingClientRect();
            return r.bottom > 0 && r.top < innerHeight;
          })
          .map((el) => `${el.getAttribute("style") ?? ""}|${el.classList.contains("num") ? el.textContent : ""}`)
          .join(";");
        return { running, sig };
      });
      same = !state.running && state.sig === last ? same + 1 : 0;
      last = state.sig;
      if (same >= 3) return true;
      await page.waitForTimeout(150);
    }
    log.push(`settle: gave up after ${maxMs} ms on ${page.url()}`);
    return false;
  };
  // Scroll through once so every "animate once on view" element has run, then back to the top.
  const scrollThrough = async () => {
    const h = await page.evaluate(() => document.body.scrollHeight);
    for (let y = 0; y < h; y += 500) {
      await page.evaluate((y) => window.scrollTo(0, y), y);
      await page.waitForTimeout(100);
    }
    await page.waitForTimeout(800);
    await page.evaluate(() => window.scrollTo(0, 0));
  };
  const pauseVideos = () => page.evaluate(() => document.querySelectorAll("video").forEach((v) => v.pause()));
  const shot = async (name, full = false) => {
    await settle();
    await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: full });
    log.push(name);
  };
  const failOnAlert = async () => {
    const alert = await page.$("main [role=alert]"); // (Next.js has its own, empty, route-announcer alert)
    if (alert) throw new Error(`alert on ${page.url()}: ${await alert.innerText()}`);
  };

  for (const [w, h, tag] of [
    [1440, 900, "desktop"],
    [390, 844, "mobile"],
  ]) {
    await page.setViewportSize({ width: w, height: h });

    // Home
    await page.goto(`${URL}/`, { waitUntil: "networkidle" });
    await page.waitForTimeout(2500); // the clip plays a little: markers have appeared
    await pauseVideos();
    await shot(`${tag}-home-hero`);
    await page.evaluate(() => document.getElementById("example").scrollIntoView());
    await page.waitForTimeout(2500); // the example's sweep and count-up
    await shot(`${tag}-home-example`);
    await scrollThrough();
    await pauseVideos();
    await shot(`${tag}-home-full`, true);

    // Analyze: empty, error, chosen, result
    await page.goto(`${URL}/analyze`, { waitUntil: "networkidle" });
    await shot(`${tag}-analyze-empty`);
    await page.locator("#analyze-file").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("not a video") });
    await shot(`${tag}-analyze-error`);
    await page.locator("#analyze-file").setInputFiles(`${VIDS}/editA.mp4`);
    await page.locator("input.field").fill("A 3, 2, 1 countdown");
    await page.waitForTimeout(1500); // the browser reads frames and sound
    await shot(`${tag}-analyze-chosen`);
    await page.getByRole("button", { name: "Analyze", exact: true }).click();
    await page.getByText("What moved the score").waitFor({ timeout: 120000 }).catch(failOnAlert);
    await failOnAlert();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(2000);
    await shot(`${tag}-analyze-result`);
    await scrollThrough();
    await shot(`${tag}-analyze-result-full`, true);

    // Compare: empty, chosen, result
    await page.goto(`${URL}/compare`, { waitUntil: "networkidle" });
    await shot(`${tag}-compare-empty`);
    await page.locator("#compare-a").setInputFiles(`${VIDS}/editA.mp4`);
    await page.locator("#compare-b").setInputFiles(`${VIDS}/editB.mp4`);
    await page.waitForTimeout(1500);
    await shot(`${tag}-compare-chosen`);
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await page.getByText(/^(Too close to call|Edit [AB] wins):/).waitFor({ timeout: 120000 }).catch(failOnAlert);
    await failOnAlert();
    await page.waitForTimeout(2000);
    await scrollThrough();
    await shot(`${tag}-compare-result-full`, true);

    // Paper pages
    for (const r of ["research", "about", "model-card"]) {
      await page.goto(`${URL}/${r}`, { waitUntil: "networkidle" });
      await shot(`${tag}-${r}`);
      await scrollThrough();
      await shot(`${tag}-${r}-full`, true);
    }

    // The phone menu
    if (tag === "mobile") {
      await page.goto(`${URL}/`, { waitUntil: "networkidle" });
      await pauseVideos();
      await page.getByRole("button", { name: /menu/i }).click();
      await shot(`${tag}-menu-open`);
    }
  }
  return log;
}
