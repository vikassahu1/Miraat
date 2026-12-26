import type { Metadata } from "next";

import { ConsentForm } from "@/components/consent-form";

export const metadata: Metadata = { title: "Before you start | Miraat" };

export default function StartPage() {
  return <ConsentForm />;
}
