import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Gallery } from "./gallery";

export const metadata: Metadata = { title: "Design | Miraat" };

export default function DesignPage() {
  if (process.env.NEXT_PUBLIC_DEMO_MODE !== "true") {
    notFound();
  }
  return <Gallery />;
}
