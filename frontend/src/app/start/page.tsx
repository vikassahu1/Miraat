import type { Metadata } from "next";

import { BesideLake } from "@/components/beside-lake";
import { ConsentForm } from "@/components/consent-form";

export const metadata: Metadata = { title: "Before you start | Miraat" };

export default function StartPage() {
  return (
    <BesideLake>
      <ConsentForm />
    </BesideLake>
  );
}
