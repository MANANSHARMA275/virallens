import type { Comparison } from "./api";

type Numbers = Pick<Comparison, "winner" | "too_close" | "difference_points" | "threshold_points">;

/**
 * The big headline of a compare result.
 *
 * The 12-point rule: below the threshold measured on validation pairs (differences under 12 points were
 * ordered correctly less than 65% of the time; the measured numbers are in site.json, final.pair_accuracy),
 * the answer is "too close to call", whatever the winner field says. The API applies the same rule; this checks it again on the numbers themselves, so the
 * headline can never announce a winner the model can't reliably pick.
 */
export function compareHeadline(c: Numbers): string {
  const tooClose = c.too_close || c.winner === null || c.difference_points < c.threshold_points;
  return tooClose ? "Too close to call" : `Edit ${c.winner!.toUpperCase()} wins`;
}

const points = (n: number) => `${n} point${n === 1 ? "" : "s"}`;

/**
 * The verdict in one plain sentence: the headline, then the gap and the cut-off it was judged against,
 * e.g. "Too close to call: 7 points apart, and our cut-off is 12."
 */
export function compareSentence(c: Numbers): string {
  const head = compareHeadline(c);
  const gap = points(Math.round(c.difference_points));
  return head === "Too close to call"
    ? `${head}: ${gap} apart, and our cut-off is ${c.threshold_points}.`
    : `${head}: ${gap} apart, past our cut-off of ${c.threshold_points}.`;
}
