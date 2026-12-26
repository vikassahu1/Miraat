"use client";

import { useRouter } from "next/navigation";

import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { useStartSession } from "@/lib/api/queries";

export function StartCheckIn() {
  const router = useRouter();
  const startSession = useStartSession();

  const start = () => startSession.mutate(undefined, { onSuccess: () => router.push("/start") });

  return (
    <div className="flex flex-col gap-3">
      <Button size="lg" onClick={start} disabled={startSession.isPending}>
        {startSession.isPending ? "Starting..." : "Start a private check-in"}
      </Button>
      {startSession.isError && <InlineError onRetry={start} />}
    </div>
  );
}
