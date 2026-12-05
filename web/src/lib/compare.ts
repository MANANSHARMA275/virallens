import type { Comparison } from "./api";

/**
 * The big headline of a compare result.
 *
 * The 12-point rule: below the threshold measured on validation pairs (differences under 12 points were
 * ordered correctly less than 65% of the time), the honest answer is "too close to call", whatever the
 * winner field says. The API applies the same rule; this checks it again on the numbers themselves, so the
 * headline can never announce a winner the model can't reliably pick.
 */
export function compareHeadline(c: Pick<Comparison, "winner" | "too_close" | "difference_points" | "threshold_points">): string {
  const tooClose = c.too_close || c.winner === null || c.difference_points < c.threshold_points;
  return tooClose ? "Too close to call" : `Edit ${c.winner!.toUpperCase()} wins`;
}
