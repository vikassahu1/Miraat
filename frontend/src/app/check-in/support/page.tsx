import type { Metadata } from "next";

import { CrisisPanel } from "@/components/crisis-panel";

export const metadata: Metadata = { title: "Support | Miraat" };

export default function SupportPage() {
  return <CrisisPanel />;
}
