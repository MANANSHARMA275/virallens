"use client";

import { useEffect, useRef } from "react";

import { Ph } from "@/components/ui/Placeholder";
import { onGsap } from "@/lib/gsap";
import { useReducedMotion } from "@/lib/hooks";

/** A number that counts up from 0 when it scrolls into view. Server-rendered with its final value. */
export default function Counter({
  value,
  decimals = 0,
  suffix = "",
  prefix = "",
  className = "",
  placeholder = false,
}: {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
  className?: string;
  /** show the "placeholder" tag next to the number while results are placeholders */
  placeholder?: boolean;
}) {
  const el = useRef<HTMLSpanElement>(null);
  const reduced = useReducedMotion();
  const format = (n: number) =>
    prefix + n.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;

  useEffect(() => {
    const node = el.current;
    if (!node || reduced) return;
    node.textContent = format(0);
    // GSAP arrives in its own chunk; the counter only needs it once it scrolls into view.
    return onGsap(({ gsap }) => {
      const obj = { n: 0 };
      const tween = gsap.to(obj, {
        n: value,
        duration: 2,
        ease: "expo.out",
        paused: true,
        onUpdate: () => (node.textContent = format(obj.n)),
      });
      const io = new IntersectionObserver(
        ([e]) => {
          if (e.isIntersecting) {
            tween.play();
            io.disconnect();
          }
        },
        { threshold: 0.6 },
      );
      io.observe(node);
      return () => {
        io.disconnect();
        tween.kill();
        node.textContent = format(value);
      };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, reduced]);

  return (
    <>
      {/* data-final: lets the screenshot script wait until the count-up has reached its end value. */}
      <span ref={el} className={`num ${className}`} data-final={format(value)}>
        {format(value)}
      </span>
      {placeholder && <Ph />}
    </>
  );
}
