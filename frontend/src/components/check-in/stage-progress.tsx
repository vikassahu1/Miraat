import { cn } from "cn";

import type { SessionView } from "@/lib/api/queries";

const STAGES = ["Understanding", "Clarifying", "Questionnaire", "Results"];

const CURRENT: Partial<Record<SessionView["state"], number>> = {
  intake: 0,
  refine: 1,
  instrument: 2,
  report: 3,
};

export function StageProgress({ session }: { session: SessionView }) {
  const current = CURRENT[session.state];
  if (current === undefined) {
    return null;
  }
  // The first turn is the description, so the follow-up count starts after it.
  const asked = Math.min(session.turns_used, session.max_turns);

  return (
    <ol aria-label="Progress" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
      {STAGES.map((stage, index) => (
        <li
          key={stage}
          aria-current={index === current ? "step" : undefined}
          className={cn(
            "border-b-2 pb-1",
            index === current
              ? "border-primary font-semibold"
              : "border-transparent text-muted-foreground",
          )}
        >
          {stage}
          {index === 1 && current === 1 && ` (${asked} of up to ${session.max_turns})`}
        </li>
      ))}
    </ol>
  );
}
