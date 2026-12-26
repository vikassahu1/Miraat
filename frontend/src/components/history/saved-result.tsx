"use client";

import Link from "next/link";

import { InlineError } from "@/components/inline-error";
import { Result } from "@/components/results/results";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/client";
import { useResult } from "@/lib/api/queries";

export function SavedResult({ id }: { id: string }) {
  const result = useResult(id);

  if (result.data) {
    return <Result result={result.data} />;
  }
  if (result.error instanceof ApiError && result.error.status === 404) {
    return (
      <div className="flex max-w-prose flex-col gap-4">
        <h1 className="text-4xl font-normal sm:text-5xl">This result is no longer here</h1>
        <Link href="/history" className="text-primary underline underline-offset-4">
          Back to your saved results
        </Link>
      </div>
    );
  }
  if (result.isError) {
    return <InlineError onRetry={() => result.refetch()} />;
  }
  return (
    <div role="status" aria-label="Loading your result" className="flex flex-col gap-3">
      <Skeleton className="h-40 w-full" />
    </div>
  );
}
