import type { Metadata } from "next";
import { Suspense } from "react";

import { AccountForm } from "@/components/account/account-form";
import { BesideLake } from "@/components/beside-lake";

export const metadata: Metadata = { title: "Account | Miraat" };

export default function AccountPage() {
  // The form reads the address, which needs a boundary for the static build.
  return (
    <BesideLake>
      <Suspense>
        <AccountForm />
      </Suspense>
    </BesideLake>
  );
}
