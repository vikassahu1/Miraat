"use client";

import Link from "next/link";
import { useState } from "react";

import { InlineError } from "@/components/inline-error";
import { ResultActions } from "@/components/results/result-actions";
import { SafetyPanel } from "@/components/results/safety-panel";
import { ScoreCard } from "@/components/results/score-card";
import { StartCheckIn } from "@/components/start-check-in";
import { Skeleton } from "@/components/ui/skeleton";
import { useSessionGate } from "@/hooks/use-session-gate";
import { ApiError } from "@/lib/api/client";
import { useResult, type ResultView } from "@/lib/api/queries";

// The score card and the safety panel show these already.
const SHOWN_ELSEWHERE = new Set(["Your score", "If you need help now"]);

export function Result({ result }: { result: ResultView }) {
  const needsAcknowledgement = result.safety_flags.length > 0;
  const [acknowledged, setAcknowledged] = useState(false);

  return (
    <div className="mx-auto flex w-full max-w-prose flex-col gap-8">
      <h1 className="sr-only">Your result</h1>

      {needsAcknowledgement && (
        <SafetyPanel
          flags={result.safety_flags}
          helplines={result.helplines}
          onAcknowledge={() => setAcknowledged(true)}
        />
      )}

      {(!needsAcknowledgement || acknowledged) && (
        <>
          <ScoreCard result={result} />
          {result.sections
            .filter(({ heading }) => !SHOWN_ELSEWHERE.has(heading))
            .map(({ heading, body }) => (
              <section key={heading} className="flex flex-col gap-2">
                <h2 className="text-2xl font-medium">{heading}</h2>
                <p className="text-lg whitespace-pre-line">{body}</p>
              </section>
            ))}
          <p>
            More helplines are on the{" "}
            <Link href="/help" className="text-primary underline underline-offset-4">
              help page
            </Link>
            .
          </p>
          <ResultActions result={result} />
        </>
      )}
    </div>
  );
}

export function Results() {
  const { session, ready } = useSessionGate("/check-in/results");
  const result = useResult(ready ? (session.data?.result_id ?? null) : null);

  if (result.data) {
    return <Result result={result.data} />;
  }
  if (result.error instanceof ApiError && result.error.status === 404) {
    return (
      <div className="flex max-w-prose flex-col gap-4">
        <h1 className="text-4xl font-normal sm:text-5xl">This result is no longer here</h1>
        <p className="text-lg">It may have been deleted. You can start a new check-in.</p>
        <StartCheckIn />
      </div>
    );
  }
  if (session.isError || result.isError) {
    return (
      <InlineError
        onRetry={() => (session.isError ? session.refetch() : result.refetch())}
      />
    );
  }
  return (
    <div role="status" aria-label="Loading your result" className="flex flex-col gap-3">
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-6 w-2/3" />
    </div>
  );
}
