import { cn } from "cn";

import type { SessionView } from "@/lib/api/queries";

const STAGES = ["Your words", "Follow-ups", "Questionnaire", "Result"];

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
    <ol aria-label="Progress" className="flex flex-wrap gap-x-1.5 gap-y-2 text-xs sm:gap-x-2 sm:text-sm">
      {STAGES.map((stage, index) => (
        <li
          key={stage}
          aria-current={index === current ? "step" : undefined}
          className={cn(
            "grow border-t-4 pt-2 transition-colors",
            index <= current ? "border-primary" : "border-border",
            index === current ? "font-semibold" : "text-muted-foreground",
          )}
        >
          {stage}
          {index === 1 && current === 1 && ` (${asked} of up to ${session.max_turns})`}
        </li>
      ))}
    </ol>
  );
}
