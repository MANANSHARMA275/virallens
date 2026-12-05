/* eslint-disable @typescript-eslint/no-unused-expressions -- the Playwright tool runs this file as one bare function expression */
// Playwright screenshots of every section at desktop (1440 px) and mobile (390 px), plus a real
// analysis and a compare run through the API the site points at (mock or real).
// Run through the Playwright MCP tool (browser_run_code with this file). Before running, set OUT and
// VIDS below: the output folder and a folder with two short test clips, edit_a.mp4 and edit_b.mp4.
//
// Why viewport shots (not element or full-page shots): several sections are pinned while you scroll,
// and an element shot captures the empty pin spacer instead of what a visitor sees.
async (page) => {
  const OUT = "/Users/manansharma/projects/virallens/docs/screenshots/milestone-a";
  const VIDS = "/private/tmp/claude-501/s/413086685700/scratchpad/vids";
  const URL = "http://localhost:3000/";
  const names = ["hero", "problem", "how", "data", "analyze", "compare", "results", "footer"];
  const log = [];
  const go = async (y) => {
    await page.evaluate((y) => window.scrollTo(0, y), y);
    await page.waitForTimeout(1600); // let scroll-driven animations settle
  };
  const box = (sel) =>
    page.evaluate((sel) => {
      const r = document.querySelector(sel).getBoundingClientRect();
      return [r.top + window.scrollY, r.height];
    }, sel);
  const shoot = async (tag, name, top, height, h, max = 4) => {
    const n = Math.min(max, Math.max(1, Math.ceil((height - h * 0.3) / (h * 0.9))));
    for (let k = 0; k < n; k++) {
      await go(top + k * h * 0.9);
      await page.screenshot({ path: `${OUT}/${tag}-${name}${n > 1 ? "-" + "abcd"[k] : ""}.png` });
    }
    return n;
  };

  for (const [w, h, tag] of [[1440, 900, "desktop"], [390, 844, "mobile"]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(URL, { waitUntil: "networkidle" });
    await page.waitForTimeout(3500); // hero intro animation
    const total = await page.evaluate(() => document.documentElement.scrollHeight);
    for (let y = 0; y < total; y += 300) {
      await page.mouse.wheel(0, 300); // scroll through once, like a visitor, so one-shot animations have played
      await page.waitForTimeout(80);
    }
    await page.waitForTimeout(3000); // smooth scrolling keeps gliding after the last wheel event: let it stop
    const boxes = await page.evaluate(() =>
      [...document.querySelectorAll("main section, footer")].map((s) => {
        const r = s.getBoundingClientRect();
        return [r.top + window.scrollY, r.height];
      }),
    );
    for (let i = 0; i < boxes.length; i++) {
      const n = await shoot(tag, `${String(i + 1).padStart(2, "0")}-${names[i]}`, ...boxes[i], h);
      log.push(`${tag} ${names[i]}: ${n} shot(s)`);
    }

    // One analysis
    await go((await box("#analyze"))[0]);
    await page.setInputFiles("#analyze input[type=file]", `${VIDS}/edit_a.mp4`);
    await page.click("#analyze button[type=submit]");
    await page.waitForTimeout(1500);
    await page.screenshot({ path: `${OUT}/${tag}-05-analyze-running.png` });
    await page.waitForSelector("#analyze >> text=Hook percentile", { timeout: 180000 });
    await page.waitForTimeout(2500);
    await shoot(tag, "05-analyze-result", ...(await box("#analyze")), h);

    // One compare. Wait for the verdict itself (the heading also contains the word "wins"); case-insensitive
    // because innerText returns the text after CSS uppercasing.
    const inputs = await page.$$("#compare input[type=file]");
    await inputs[0].setInputFiles(`${VIDS}/edit_a.mp4`);
    await inputs[1].setInputFiles(`${VIDS}/edit_b.mp4`);
    await page.click("#compare button[type=submit]");
    await page.waitForFunction(
      () => /too close to call|edit [ab] wins/i.test(document.querySelector("#compare").innerText),
      null,
      { timeout: 300000 },
    );
    await page.waitForTimeout(2500);
    await shoot(tag, "06-compare-result", ...(await box("#compare")), h);
    log.push(`${tag}: analyze + compare done`);
  }
  return log;
}
