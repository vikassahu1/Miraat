import type { Metadata } from "next";

import { History } from "@/components/history/history";

export const metadata: Metadata = { title: "Saved results | Miraat" };

export default function HistoryPage() {
  return <History />;
}
