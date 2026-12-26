"use client";

import { cn } from "cn";
import { LifeBuoy, Menu } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

const LINKS = [
  { href: "/#how-it-works", label: "How it works" },
  { href: "/#what-it-covers", label: "What it covers" },
  { href: "/about", label: "About" },
  { href: "/history", label: "Saved results" },
];

export function SiteHeader() {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  // During a check-in only the way home and the way to help stay.
  const focused = pathname.startsWith("/check-in");

  return (
    <header
      className={cn(
        "sticky top-0 z-40",
        pathname === "/" ? "bg-sky text-ink" : "border-b bg-background",
      )}
    >
      <div className="mx-auto flex h-18 w-full max-w-6xl items-center gap-2 px-4 sm:px-6">
        <Link href="/" className="mr-auto text-2xl font-semibold tracking-tight">
          Miraat
        </Link>
        {!focused && (
          <nav aria-label="Main" className="mr-4 hidden items-center gap-1 md:flex">
            {LINKS.map(({ href, label }) => (
              <Link
                key={href}
                href={href}
                aria-current={pathname === href ? "page" : undefined}
                className="inline-flex h-10 items-center rounded-full px-3 underline-offset-8 hover:underline aria-[current]:underline"
              >
                {label}
              </Link>
            ))}
          </nav>
        )}
        <Button
          asChild
          variant="outline"
          className={cn(
            pathname === "/" &&
              "border-ink bg-transparent text-ink hover:bg-ink hover:text-sky dark:border-ink dark:bg-transparent dark:hover:bg-ink",
          )}
        >
          <Link href="/help">
            <LifeBuoy aria-hidden />
            Get help now
          </Link>
        </Button>
        {!focused && (
          <Dialog open={menuOpen} onOpenChange={setMenuOpen}>
            <DialogTrigger asChild>
              <Button variant="ghost" className={cn("w-10 px-0 md:hidden", pathname === "/" && "hover:bg-ink/10 hover:text-ink")} aria-label="Menu">
                <Menu aria-hidden className="size-5" />
              </Button>
            </DialogTrigger>
            <DialogContent className="top-4 translate-y-0 p-6">
              <DialogTitle className="sr-only">Menu</DialogTitle>
              <DialogDescription className="sr-only">Pages on this site</DialogDescription>
              <nav aria-label="Menu" className="flex flex-col">
                {LINKS.map(({ href, label }) => (
                  <Link
                    key={href}
                    href={href}
                    onClick={() => setMenuOpen(false)}
                    className="flex min-h-13 items-center text-2xl"
                  >
                    {label}
                  </Link>
                ))}
              </nav>
            </DialogContent>
          </Dialog>
        )}
      </div>
    </header>
  );
}
