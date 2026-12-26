"use client";

import Link from "next/link";

import { DataSettings } from "@/components/history/data-settings";
import { SavedResults } from "@/components/history/saved-results";
import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAccount, useSavedResults } from "@/lib/api/queries";

export function History() {
  const account = useAccount();
  const signedIn = account.data?.authenticated === true;
  const saved = useSavedResults(signedIn);

  if (account.isError) {
    return <InlineError onRetry={() => account.refetch()} />;
  }
  if (account.isPending) {
    return (
      <div role="status" aria-label="Loading" className="flex flex-col gap-3">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-16 w-full" />
      </div>
    );
  }
  if (!signedIn) {
    return (
      <div className="flex max-w-prose flex-col gap-4">
        <h1 className="text-4xl font-normal sm:text-5xl">Your saved results</h1>
        <p className="text-lg">Sign in to see the results you saved.</p>
        <Button size="lg" asChild className="self-start">
          <Link href="/account">Sign in or create an account</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8">
      <h1 className="text-4xl font-normal sm:text-5xl">Your saved results</h1>
      <SavedResults results={saved.data} failed={saved.isError} onRetry={() => saved.refetch()} />
      <DataSettings />
    </div>
  );
}
