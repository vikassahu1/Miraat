import type { ReactNode } from "react";

import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteHeader />
      {/* A page that marks itself full-bleed sets its own width and spacing. */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 has-data-full-bleed:max-w-none has-data-full-bleed:p-0 sm:px-6 sm:py-14">
        {children}
      </main>
      <SiteFooter />
    </>
  );
}
