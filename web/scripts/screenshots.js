/* eslint-disable @typescript-eslint/no-unused-expressions -- the Playwright tool runs this file as one bare function expression */
// Playwright screenshots of every section at desktop (1440 px) and mobile (390 px), plus a real
// analysis and a compare run through the API the site points at (mock or real).
// Run through the Playwright MCP tool (browser_run_code with this file). Before running, set OUT, URL
// and VIDS below: the output folder, the site, and a folder with two short clips, edit_a.mp4 and edit_b.mp4.
//
// Why viewport shots (not element or full-page shots): several sections are pinned while you scroll,
// and an element shot captures the empty pin spacer instead of what a visitor sees.
//
// Why settle() instead of a fixed wait: a fixed 1.6 s caught counters and bars mid-animation. settle()
// waits until the page has actually stopped moving: fonts loaded, every counter on screen at its final
// value (the data-final attribute), no CSS/Web animation running, and the animated elements' positions
// and opacities unchanged over several samples.
async (page) => {
  const OUT = "/Users/manansharma/projects/virallens/docs/screenshots/final";
  const VIDS = "/private/tmp/vids";
  const URL = "http://localhost:3000/";
  const names = ["hero", "problem", "how", "data", "analyze", "compare", "results", "footer"];
  const log = [];

  // What scroll-driven animations move: the hero/problem/how/data/results elements and every counter.
  const MOVING = ".hero-copy, #hero-title, .problem-word, .problem-note, [class*='hw-'], .dead-bar, .dead-value, [class*='abl-'], [data-final]";
  const settle = async (maxMs = 10000) => {
    const t0 = Date.now();
    await page.evaluate(() => document.fonts.ready);
    let last = "";
    let same = 0;
    while (Date.now() - t0 < maxMs) {
      const state = await page.evaluate((sel) => {
        const inView = (el) => {
          const r = el.getBoundingClientRect();
          return r.bottom > 0 && r.top < innerHeight;
        };
        // a counter fully on screen must have finished counting up (partly visible ones may not have started)
        const counting = [...document.querySelectorAll("[data-final]")].some((el) => {
          const r = el.getBoundingClientRect();
          return r.top >= 0 && r.bottom <= innerHeight && el.textContent !== el.dataset.final;
        });
        const running = document
          .getAnimations()
          .some((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations !== Infinity);
        const sig = [...document.querySelectorAll(sel)]
          .filter(inView)
          .map((el) => {
            const s = getComputedStyle(el);
            // GSAP moves SVG shapes through their transform attribute, not CSS: check both.
            const svgT = el.getAttribute("transform") ?? "";
            return `${s.transform}|${svgT}|${s.opacity}|${s.filter}|${el.textContent?.length < 12 ? el.textContent : ""}`;
          })
          .join(";");
        return { busy: counting || running, sig: `${scrollY}#${sig}` };
      }, MOVING);
      same = !state.busy && state.sig === last ? same + 1 : 0;
      last = state.sig;
      if (same >= 3) return true; // ~4 identical samples in a row: nothing is moving
      await page.waitForTimeout(150);
    }
    log.push(`settle: gave up after ${maxMs} ms at y=${await page.evaluate(() => scrollY)}`);
    return false;
  };
  const go = async (y) => {
    await page.evaluate((y) => window.scrollTo(0, y), y);
    await page.waitForTimeout(300); // let the scroll event reach GSAP before measuring
    await settle();
  };
  // An error message (e.g. 429: the API's hourly per-IP limit) ends the run at once instead of
  // waiting out the timeout. For a long local run, start the API with a higher RATE_LIMIT_PER_HOUR.
  const failOnAlert = async (sel) => {
    const alert = await page.$(`${sel} [role=alert]`);
    if (alert) throw new Error(`${sel}: ${await alert.innerText()}`);
  };
  const box = (sel) =>
    page.evaluate((sel) => {
      const r = document.querySelector(sel).getBoundingClientRect();
      return [r.top + window.scrollY, r.height];
    }, sel);
  const shoot = async (file, top, height, h, max = 3) => {
    const n = Math.min(max, Math.max(1, Math.ceil((height - h * 0.3) / (h * 0.9))));
    // Spread the shots from the section's top to its end, so the last one shows a pinned section's
    // finished state (e.g. the How-it-works diagram with its score).
    const step = n > 1 ? Math.max(0, height - h) / (n - 1) : 0;
    for (let k = 0; k < n; k++) {
      await go(top + k * step);
      await page.screenshot({ path: `${OUT}/${file}${n > 1 ? "-" + (k + 1) : ""}.png` });
    }
    return n;
  };

  for (const [w, h] of [[1440, 900], [390, 844]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(URL, { waitUntil: "networkidle" });
    await settle();
    const total = await page.evaluate(() => document.documentElement.scrollHeight);
    for (let y = 0; y < total; y += 300) {
      await page.mouse.wheel(0, 300); // scroll through once, like a visitor, so one-shot animations have played
      await page.waitForTimeout(80);
    }
    await settle();
    const boxes = await page.evaluate(() =>
      [...document.querySelectorAll("main section, footer")].map((s) => {
        const r = s.getBoundingClientRect();
        return [r.top + window.scrollY, r.height];
      }),
    );
    for (let i = 0; i < boxes.length; i++) {
      const n = await shoot(`${w}-${String(i + 1).padStart(2, "0")}-${names[i]}`, ...boxes[i], h);
      log.push(`${w} ${names[i]}: ${n} shot(s)`);
    }

    // One analysis
    await go((await box("#analyze"))[0]);
    await page.setInputFiles("#analyze input[type=file]", `${VIDS}/edit_a.mp4`);
    await page.click("#analyze button[type=submit]");
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll("#analyze .label")].some((e) => e.textContent === "Hook percentile") ||
        document.querySelector("#analyze [role=alert]"),
      null,
      { timeout: 300000 },
    );
    await failOnAlert("#analyze");
    await shoot(`${w}-05-analyze-result`, ...(await box("#analyze")), h);

    // One compare. Wait for the verdict itself (the heading also contains the word "wins"); case-insensitive
    // because innerText returns the text after CSS uppercasing.
    const inputs = await page.$$("#compare input[type=file]");
    await inputs[0].setInputFiles(`${VIDS}/edit_a.mp4`);
    await inputs[1].setInputFiles(`${VIDS}/edit_b.mp4`);
    await page.click("#compare button[type=submit]");
    await page.waitForFunction(
      () =>
        /too close to call|edit [ab] wins/i.test(document.querySelector("#compare").innerText) ||
        document.querySelector("#compare [role=alert]"),
      null,
      { timeout: 600000 },
    );
    await failOnAlert("#compare");
    await shoot(`${w}-06-compare-result`, ...(await box("#compare")), h);
    log.push(`${w}: analyze + compare done`);
  }
  return log;
}
