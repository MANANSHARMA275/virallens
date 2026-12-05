// Run with: pnpm test
import assert from "node:assert/strict";
import { test } from "node:test";

import { firstCutMarker, reasonMoment, reasonSentence, signed, silenceShades, tipReason } from "./moments.ts";

const video = {
  duration_s: 8,
  has_audio: 1,
  cuts_first3s: 1,
  seconds_to_first_cut: 2.7,
  loudness_db_first3s: -21,
  silence_share_first3s: 0.25,
  is_vertical: 1,
  has_title: 1,
  has_description: 0,
};

test("a first cut inside the window is a key marker at its time", () => {
  assert.deepEqual(firstCutMarker(video), { id: "cut", t: 2.7, label: "First cut", key: true });
});

test("a first cut after 5 s sits at the edge and says when it really happens", () => {
  const m = firstCutMarker({ ...video, seconds_to_first_cut: 19.7, duration_s: 30 });
  assert.equal(m?.t, 5);
  assert.equal(m?.beyond, true);
  assert.equal(m?.label, "First cut at 19.7 s");
});

test("the server's 'first cut = video end' means there was no cut", () => {
  assert.equal(firstCutMarker({ ...video, seconds_to_first_cut: 8 })?.label, "No cut in the video");
});

test("first-3-seconds reasons point at the 0-3 s span; the title points nowhere", () => {
  assert.deepEqual(reasonMoment({ feature: "motion_first3s" }, video), { kind: "span", from: 0, to: 3 });
  assert.deepEqual(reasonMoment({ feature: "seconds_to_first_cut" }, video), { kind: "at", t: 2.7 });
  assert.equal(reasonMoment({ feature: "text_score" }, video), null);
});

test("silent stretches carry the API's share, not one the browser made up", () => {
  const s = silenceShades([[0, 0.5], [1, 1.25]], 0.25);
  assert.equal(s.length, 2);
  assert.equal(s[0].label, "Silent (25% of the first 3 s)");
});

test("each rule-based tip links to the reason it was written from", () => {
  const reasons = [{ feature: "motion_first3s" }, { feature: "text_score" }, { feature: "loudness_db_first3s" }];
  assert.equal(tipReason("Your opening is at -21 dB: try making the opening louder.", reasons), 2);
  assert.equal(tipReason("Try a title that says plainly what the viewer will see.", reasons), 1);
  assert.equal(tipReason("Keep movement in the first 3 seconds.", reasons), 0);
  assert.equal(tipReason("Post at a good time.", reasons), -1);
});

test("signs are always written out, with a real minus sign", () => {
  assert.equal(signed(2.6), "+2.6");
  assert.equal(signed(-1.6), "−1.6");
  assert.match(reasonSentence({ feature: "loudness_db_first3s", effect_points: -0.9 }), /lowered this score by about 0\.9 points/);
});
