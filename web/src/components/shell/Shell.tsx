import { ViewTransition } from "react";

import Footer from "./Footer";
import Nav from "./Nav";

/**
 * The frame every page shares. `surface` picks the palette: graphite for the tools, paper for reading.
 * Each surface sets the same CSS variables (globals.css), so Nav and Footer need no colour logic.
 * <ViewTransition> cross-fades the page content on navigation where the browser supports it.
 */
export default function Shell({ surface, children }: { surface: "tool" | "paper"; children: React.ReactNode }) {
  return (
    <div className={`surface-${surface} flex min-h-svh flex-col bg-bg text-fg`}>
      <a href="#main" className="sr-only-focusable btn-primary fixed top-2 left-2 z-50">
        Skip to content
      </a>
      <Nav />
      <ViewTransition>
        <main id="main" className="flex-1">
          {children}
        </main>
      </ViewTransition>
      <Footer />
    </div>
  );
}
