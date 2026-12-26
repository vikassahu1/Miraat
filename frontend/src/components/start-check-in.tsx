"use client";

import { useRouter } from "next/navigation";

import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { useStartSession } from "@/lib/api/queries";

type StartCheckInProps = {
  label?: string;
  variant?: "default" | "outline";
  className?: string;
};

export function StartCheckIn({
  label = "Start a private check-in",
  variant,
  className,
}: StartCheckInProps) {
  const router = useRouter();
  const startSession = useStartSession();

  const start = () => startSession.mutate(undefined, { onSuccess: () => router.push("/start") });

  return (
    <div className="flex flex-col gap-3">
      <Button
        size="lg"
        variant={variant}
        className={className}
        onClick={start}
        disabled={startSession.isPending}
      >
        {startSession.isPending ? "Starting..." : label}
      </Button>
      {startSession.isError && <InlineError onRetry={start} />}
    </div>
  );
}
