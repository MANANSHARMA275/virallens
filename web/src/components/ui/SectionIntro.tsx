import type { ReactNode } from "react";

/** Section opener: a small mono index + label, then a giant display title and an optional serif lede. */
export default function SectionIntro({ index, label, title, children, id }: {
  index: string;
  label: string;
  title: ReactNode;
  children?: ReactNode;
  id?: string;
}) {
  return (
    <header className="mx-auto grid max-w-[1400px] gap-8 px-6 md:grid-cols-12 md:px-10">
      <p className="label md:col-span-2 md:pt-3">
        <span className="text-accent">{index}</span> / {label}
      </p>
      <div className="md:col-span-10">
        <h2 id={id} className="display text-[clamp(3rem,8.5vw,8.5rem)]">
          {title}
        </h2>
        {children && <div className="mt-8 max-w-2xl text-xl text-paper/80 md:text-2xl">{children}</div>}
      </div>
    </header>
  );
}
