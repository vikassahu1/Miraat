import type { Metadata } from "next";

import { CheckIn } from "@/components/check-in/check-in";

export const metadata: Metadata = { title: "Check-in | Miraat" };

export default function CheckInPage() {
  return <CheckIn />;
}
