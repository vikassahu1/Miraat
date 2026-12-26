import type { Metadata } from "next";

import { SavedResult } from "@/components/history/saved-result";

export const metadata: Metadata = { title: "Saved result | Miraat" };

export default async function SavedResultPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SavedResult id={id} />;
}
