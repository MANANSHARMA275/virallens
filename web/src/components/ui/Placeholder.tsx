import { PLACEHOLDER } from "@/lib/site";

/** A small visible tag next to a number while site.json holds placeholder values. Renders nothing otherwise
 * (a production build refuses placeholder numbers anyway: see the guard in next.config). */
export function Ph() {
  if (!PLACEHOLDER) return null;
  return (
    <span className="ml-1.5 inline-block rounded-[2px] border border-hurts px-1 align-middle text-sm leading-none text-hurts">
      placeholder
    </span>
  );
}
