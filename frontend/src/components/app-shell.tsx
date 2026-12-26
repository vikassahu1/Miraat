import { LifeBuoy } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <>
      <header className="sticky top-0 z-40 border-b bg-background">
        <div className="mx-auto flex w-full max-w-5xl items-center justify-between gap-4 px-4 py-3">
          <Link href="/" className="text-lg font-semibold">
            Miraat
          </Link>
          <Button asChild variant="outline">
            <Link href="/help">
              <LifeBuoy aria-hidden />
              Get help now
            </Link>
          </Button>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">{children}</main>
      <footer className="mx-auto flex w-full max-w-5xl flex-col gap-3 px-4 py-8 text-sm text-muted-foreground">
        <nav aria-label="Footer" className="flex gap-6">
          <Link href="/help" className="inline-flex min-h-6 items-center underline underline-offset-4">
            Helplines
          </Link>
          <Link href="/about" className="inline-flex min-h-6 items-center underline underline-offset-4">
            How it works
          </Link>
          <Link href="/account" className="inline-flex min-h-6 items-center underline underline-offset-4">
            Account
          </Link>
        </nav>
        <p>Miraat is a screening tool. It does not diagnose.</p>
      </footer>
    </>
  );
}
