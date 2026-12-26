"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Conversation } from "@/components/check-in/conversation";
import { InlineError } from "@/components/inline-error";
import { Skeleton } from "@/components/ui/skeleton";
import { useCurrentSession } from "@/lib/api/queries";

const ELSEWHERE = { consent: "/start", crisis: "/check-in/support" } as const;

export function CheckIn() {
  const router = useRouter();
  const session = useCurrentSession();
  const state = session.data?.state;
  const elsewhere = state === "consent" || state === "crisis" ? ELSEWHERE[state] : undefined;

  useEffect(() => {
    if (elsewhere) {
      router.replace(elsewhere);
    }
  }, [elsewhere, router]);

  if (session.data && !elsewhere) {
    return <Conversation key={session.data.id} session={session.data} />;
  }
  if (session.isError) {
    return <InlineError onRetry={() => session.refetch()} />;
  }
  return (
    <div role="status" aria-label="Loading your check-in" className="flex flex-col gap-3">
      <Skeleton className="h-6 w-2/3" />
      <Skeleton className="h-32 w-full" />
    </div>
  );
}
