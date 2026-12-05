// Run with: pnpm test   (Node's built-in test runner; Node runs TypeScript directly)
import assert from "node:assert/strict";
import { test } from "node:test";

import { compareHeadline, compareSentence } from "./compare.ts";

const base = { threshold_points: 12 };

test("a difference of 12 points or more names the winner", () => {
  assert.equal(compareHeadline({ ...base, winner: "b", too_close: false, difference_points: 12 }), "Edit B wins");
  assert.equal(compareHeadline({ ...base, winner: "a", too_close: false, difference_points: 30 }), "Edit A wins");
});

test("below 12 points it is too close to call", () => {
  assert.equal(compareHeadline({ ...base, winner: null, too_close: true, difference_points: 11 }), "Too close to call");
  assert.equal(compareHeadline({ ...base, winner: null, too_close: true, difference_points: 0 }), "Too close to call");
});

test("never announces a winner below the threshold, even if the winner field is set", () => {
  assert.equal(compareHeadline({ ...base, winner: "a", too_close: false, difference_points: 4 }), "Too close to call");
});

test("the verdict sentence states the gap and the cut-off", () => {
  assert.equal(
    compareSentence({ ...base, winner: null, too_close: true, difference_points: 7 }),
    "Too close to call: 7 points apart, and our cut-off is 12.",
  );
  assert.equal(
    compareSentence({ ...base, winner: "b", too_close: false, difference_points: 18 }),
    "Edit B wins: 18 points apart, past our cut-off of 12.",
  );
  assert.equal(compareSentence({ ...base, winner: null, too_close: true, difference_points: 1 }), "Too close to call: 1 point apart, and our cut-off is 12.");
});

test("the sentence follows the 12-point rule even if the winner field is set", () => {
  assert.match(compareSentence({ ...base, winner: "a", too_close: false, difference_points: 4 }), /^Too close to call/);
});
