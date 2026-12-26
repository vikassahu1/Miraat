"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";

import { HelplineCard } from "@/components/helpline-card";
import { emergencyFirst } from "@/components/helplines-list";
import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useCurrentSession, useHelplines, useStartSession } from "@/lib/api/queries";

export function CrisisPanel() {
  const router = useRouter();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const session = useCurrentSession();
  const helplines = useHelplines();
  const endSession = useStartSession();

  // Ending the session swaps in a fresh one, which must not send the user to the check-in.
  const notInCrisis =
    endSession.isIdle && session.data !== undefined && session.data.state !== "crisis";

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    if (notInCrisis) {
      router.replace("/check-in");
    }
  }, [notInCrisis, router]);

  const end = () => endSession.mutate(undefined, { onSuccess: () => router.replace("/") });
  const message = session.data?.turns.findLast((turn) => turn.role === "assistant")?.content;

  return (
    <div className="mx-auto flex w-full max-w-prose flex-col gap-6">
      <h1 ref={headingRef} tabIndex={-1} className="text-3xl font-semibold outline-none">
        You deserve support right now
      </h1>
      {session.isPending && <Skeleton className="h-24 w-full" />}
      {session.isError && <InlineError onRetry={() => session.refetch()} />}
      {message && <p className="text-lg whitespace-pre-wrap">{message}</p>}

      {helplines.isPending && (
        <div role="status" aria-label="Loading helplines">
          <Skeleton className="h-32 w-full" />
        </div>
      )}
      {helplines.isError && <InlineError onRetry={() => helplines.refetch()} />}
      {helplines.data && (
        <ul aria-label="Helplines" className="flex flex-col gap-4">
          {emergencyFirst(helplines.data).map((helpline) => (
            <li key={helpline.name}>
              <HelplineCard helpline={helpline} />
            </li>
          ))}
        </ul>
      )}

      {endSession.isError && <InlineError onRetry={end} />}
      <div className="flex flex-col gap-3 sm:flex-row">
        <Button size="lg" asChild>
          <Link href="/help">Show me more resources</Link>
        </Button>
        <Button size="lg" variant="outline" onClick={end} disabled={endSession.isPending}>
          End session
        </Button>
      </div>
    </div>
  );
}
