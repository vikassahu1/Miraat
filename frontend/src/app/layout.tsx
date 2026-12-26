import type { Metadata } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";

import { AppShell } from "@/components/app-shell";
import { Providers } from "@/components/providers";
import "./globals.css";

const figtree = localFont({
  src: "../fonts/figtree-latin.woff2",
  weight: "300 900",
  variable: "--font-figtree",
});

export const metadata: Metadata = {
  title: "Miraat | A private mental health check-in",
  description:
    "Say how you have been feeling, answer a trusted questionnaire and see what your score means. Private, and not a diagnosis.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      data-scroll-behavior="smooth"
      className={`${figtree.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
