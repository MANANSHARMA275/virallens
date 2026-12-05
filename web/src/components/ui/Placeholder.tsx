import { PLACEHOLDER } from "@/lib/site";

/** A small visible tag next to a number while the results are placeholders. Renders nothing otherwise. */
export function Ph() {
  if (!PLACEHOLDER) return null;
  return (
    <span className="ml-1.5 inline-block rounded-sm border border-warn/70 px-1 py-px align-middle font-mono text-[10px] leading-none tracking-wide text-warn normal-case">
      placeholder
    </span>
  );
}

/** A thin strip on the bottom edge so nobody mistakes the placeholder build for real results.
 * A strip, not a floating box: a box in the corner covered body text on narrow sections. */
export function PlaceholderBanner() {
  if (!PLACEHOLDER) return null;
  return (
    <p role="note" className="fixed inset-x-0 bottom-0 z-[70] border-t border-warn/60 bg-ink/95 py-1 text-center font-mono text-[11px] tracking-wide text-warn">
      Placeholder numbers: real results pending (Phase E)
    </p>
  );
}
