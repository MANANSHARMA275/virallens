// Run with: pnpm test   (Node's built-in test runner; Node runs TypeScript directly)
import assert from "node:assert/strict";
import { test } from "node:test";

import { compareHeadline } from "./compare.ts";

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
