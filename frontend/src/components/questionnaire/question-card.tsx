import { useEffect, useRef, type KeyboardEvent } from "react";

import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { QuestionnaireItem } from "@/lib/api/queries";

type QuestionCardProps = {
  stem: string;
  item: QuestionnaireItem;
  value: number | undefined;
  onSelect: (score: number) => void;
  onNext: () => void;
};

export function QuestionCard({ stem, item, value, onSelect, onNext }: QuestionCardProps) {
  const groupRef = useRef<HTMLDivElement>(null);

  // So the number keys work as soon as the question appears.
  useEffect(() => {
    const radios = groupRef.current?.querySelectorAll<HTMLElement>("[role=radio]");
    (groupRef.current?.querySelector<HTMLElement>("[data-state=checked]") ?? radios?.[0])?.focus();
  }, []);

  const onKeyDown = (event: KeyboardEvent) => {
    const onRadio = (event.target as HTMLElement).getAttribute("role") === "radio";
    const option = item.options[Number(event.key) - 1];
    if (option && !event.ctrlKey && !event.metaKey && !event.altKey) {
      onSelect(option.score);
    } else if (event.key === "Enter" && onRadio && value !== undefined) {
      onNext();
    }
  };

  return (
    <div className="flex flex-col gap-5" onKeyDown={onKeyDown}>
      <p className="text-muted-foreground">{stem}</p>
      <h2 id={`item-${item.id}`} className="text-3xl font-normal sm:text-4xl">
        {item.text}
      </h2>
      <RadioGroup
        ref={groupRef}
        aria-labelledby={`item-${item.id}`}
        value={value === undefined ? "" : String(value)}
        onValueChange={(next) => onSelect(Number(next))}
        className="gap-3"
      >
        {item.options.map(({ label, score }, index) => (
          <label
            key={score}
            className="flex min-h-16 cursor-pointer items-center gap-4 rounded-xl border bg-card px-5 py-3 text-lg has-data-[state=checked]:border-primary transition-colors hover:border-input has-data-[state=checked]:bg-dawn has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
          >
            <RadioGroupItem value={String(score)} />
            <span className="flex-1">{label}</span>
            <span aria-hidden className="text-sm text-muted-foreground">
              {index + 1}
            </span>
          </label>
        ))}
      </RadioGroup>
      <p className="text-sm text-muted-foreground pointer-coarse:hidden">
        Press a number to choose an answer, then Enter for the next question.
      </p>
    </div>
  );
}
