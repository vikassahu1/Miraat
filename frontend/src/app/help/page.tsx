import type { Metadata } from "next";

import { Callout } from "@/components/callout";
import { HelplinesList } from "@/components/helplines-list";

export const metadata: Metadata = { title: "Get help now | Miraat" };

export default function HelpPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8">
      <div className="flex max-w-prose flex-col gap-3">
        <h1 className="text-4xl font-normal sm:text-5xl">Get help now</h1>
        <p className="text-lg text-muted-foreground">
          You do not have to wait for a result. If you are in danger, call the emergency number
          first. These services are free to contact.
        </p>
      </div>
      <Callout>
        Miraat does not give crisis support. It is a screening tool, so these services are
        the right place to start.
      </Callout>
      <HelplinesList />
    </div>
  );
}
