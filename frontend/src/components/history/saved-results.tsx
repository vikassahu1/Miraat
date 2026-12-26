"use client";

import Link from "next/link";
import { useState } from "react";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDeleteResult, type ResultSummary } from "@/lib/api/queries";

const INSTRUMENT_NAMES: Record<string, string> = {
  phq9: "PHQ-9",
  gad7: "GAD-7",
  pcl5: "PCL-5",
  audit: "AUDIT",
};

const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { dateStyle: "medium" });

type SavedResultsProps = {
  results: ResultSummary[] | undefined;
  failed: boolean;
  onRetry: () => void;
};

export function SavedResults({ results, failed, onRetry }: SavedResultsProps) {
  const [deleting, setDeleting] = useState<ResultSummary | null>(null);
  const deleteResult = useDeleteResult();

  const confirmDelete = () => {
    if (deleting) {
      deleteResult.mutate(deleting.id, { onSuccess: () => setDeleting(null) });
    }
  };
  const closeDialog = () => {
    setDeleting(null);
    deleteResult.reset();
  };

  if (failed) {
    return <InlineError onRetry={onRetry} />;
  }
  if (!results) {
    return (
      <div role="status" aria-label="Loading your saved results" className="flex flex-col gap-3">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    );
  }
  if (results.length === 0) {
    return (
      <div className="flex flex-col gap-3 rounded-lg border bg-card p-6">
        <h2 className="text-xl font-semibold">Nothing saved yet</h2>
        <p>
          A result shows here only if you save it to your account. Finish a check-in, then choose
          Save to an account.
        </p>
        <Button asChild className="self-start">
          <Link href="/">Start a check-in</Link>
        </Button>
      </div>
    );
  }

  return (
    <>
      <ul aria-label="Saved results" className="flex flex-col divide-y rounded-lg border bg-card">
        {results.map((result) => {
          const name = INSTRUMENT_NAMES[result.instrument_id] ?? result.instrument_id;
          return (
            <li
              key={result.id}
              className="flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between"
            >
              <div className="md:grid md:grid-cols-3 md:gap-6">
                <p className="font-semibold md:w-32">{formatDate(result.created_at)}</p>
                <p className="md:w-32">{name}</p>
                <p className="capitalize text-muted-foreground md:text-foreground">{result.band}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href={`/history/${result.id}`}>
                    View<span className="sr-only"> {name} result from {formatDate(result.created_at)}</span>
                  </Link>
                </Button>
                <Button variant="outline" size="sm" asChild>
                  <a href={`/api/results/${encodeURIComponent(result.id)}/pdf`} download>
                    PDF<span className="sr-only"> for {name} result from {formatDate(result.created_at)}</span>
                  </a>
                </Button>
                <Button variant="outline" size="sm" onClick={() => setDeleting(result)}>
                  Delete<span className="sr-only"> {name} result from {formatDate(result.created_at)}</span>
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
      <ConfirmDialog
        open={deleting !== null}
        title="Delete this result?"
        description="It is removed from your account for good. A PDF you already downloaded stays with you."
        confirmLabel="Delete"
        pendingLabel="Deleting..."
        pending={deleteResult.isPending}
        failed={deleteResult.isError}
        onConfirm={confirmDelete}
        onClose={closeDialog}
      />
    </>
  );
}
