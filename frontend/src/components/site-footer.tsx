"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { EVAL_REPORT_URL, REPOSITORY_URL } from "@/lib/links";

const GROUPS = [
  {
    title: "Miraat",
    links: [
      { href: "/#how-it-works", label: "How it works" },
      { href: "/#what-it-covers", label: "What it covers" },
      { href: "/about", label: "About" },
    ],
  },
  {
    title: "For you",
    links: [
      { href: "/help", label: "Helplines" },
      { href: "/history", label: "Saved results" },
      { href: "/account", label: "Account" },
    ],
  },
  {
    title: "The project",
    links: [
      { href: REPOSITORY_URL, label: "Code on GitHub" },
      { href: EVAL_REPORT_URL, label: "Test report" },
    ],
  },
];

export function SiteFooter() {
  // A check-in keeps the page quiet, so only the reminder stays.
  if (usePathname().startsWith("/check-in")) {
    return (
      <footer className="px-4 py-8 text-center text-sm text-muted-foreground">
        Miraat is a screening tool. It does not diagnose.
      </footer>
    );
  }

  return (
    <footer className="bg-lake text-lake-foreground">
      <div className="mx-auto grid w-full max-w-6xl gap-12 px-4 py-14 sm:px-6 lg:grid-cols-[1fr_1.4fr]">
        <div className="flex flex-col gap-3">
          <p className="text-2xl font-semibold tracking-tight">Miraat</p>
          <p className="max-w-xs text-lake-muted">
            Miraat is a screening tool. It does not diagnose, and it is not a crisis service.
          </p>
        </div>
        <nav aria-label="Footer" className="grid grid-cols-2 gap-8 sm:grid-cols-3">
          {GROUPS.map(({ title, links }) => (
            <div key={title} className="flex flex-col gap-2">
              <p className="text-lake-muted">{title}</p>
              <ul className="flex flex-col gap-1">
                {links.map(({ href, label }) => (
                  <li key={href}>
                    <Link
                      href={href}
                      className="inline-flex min-h-8 items-center underline-offset-4 hover:underline"
                    >
                      {label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
      </div>
      <p className="mx-auto w-full max-w-6xl px-4 pb-10 text-sm text-lake-muted sm:px-6">
        Photos: Michelle Frechette (WordPress Photos), Sergei Gussev and Kristin Hardwick
        (StockSnap), all CC0.
      </p>
    </footer>
  );
}
