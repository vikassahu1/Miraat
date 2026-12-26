import { HelplineCard } from "@/components/helpline-card";
import { emergencyFirst } from "@/components/helplines-list";
import { Button } from "@/components/ui/button";
import type { Helpline } from "@/lib/api/queries";

const FLAG_MESSAGES: Record<string, string> = {
  self_harm_thoughts: "One of your answers was about thoughts of hurting yourself.",
};
const OTHER_FLAG_MESSAGE = "One of your answers needs attention.";

type SafetyPanelProps = {
  flags: string[];
  helplines: Helpline[];
  onAcknowledge: () => void;
};

export function SafetyPanel({ flags, helplines, onAcknowledge }: SafetyPanelProps) {
  return (
    <section aria-labelledby="safety-heading" className="flex flex-col gap-4">
      <h2 id="safety-heading" className="text-2xl font-semibold">
        Please read this first
      </h2>
      <ul className="text-lg">
        {flags.map((flag) => (
          <li key={flag}>{FLAG_MESSAGES[flag] ?? OTHER_FLAG_MESSAGE}</li>
        ))}
      </ul>
      <p className="text-lg">
        You do not have to deal with this alone. These services are free to contact, and they can
        help now.
      </p>
      <ul aria-label="Helplines" className="flex flex-col gap-4">
        {emergencyFirst(helplines).map((helpline) => (
          <li key={helpline.name}>
            <HelplineCard helpline={helpline} />
          </li>
        ))}
      </ul>
      <Button size="lg" className="self-start" onClick={onAcknowledge}>
        I have seen this
      </Button>
    </section>
  );
}
