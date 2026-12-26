import { Button } from "@/components/ui/button";
import type { QuestionnaireItem } from "@/lib/api/queries";

type ReviewListProps = {
  items: QuestionnaireItem[];
  answers: Record<string, number>;
  onChange: (index: number) => void;
};

export function ReviewList({ items, answers, onChange }: ReviewListProps) {
  return (
    <ol className="flex flex-col divide-y rounded-lg border bg-card">
      {items.map((item, index) => {
        const answer = item.options.find((option) => option.score === answers[item.id]);
        return (
          <li key={item.id} className="flex items-start justify-between gap-4 p-4">
            <div>
              <p>{item.text}</p>
              <p className={answer ? "font-semibold" : "text-destructive"}>
                {answer?.label ?? "Not answered"}
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={() => onChange(index)}>
              Change
              <span className="sr-only"> answer to question {index + 1}</span>
            </Button>
          </li>
        );
      })}
    </ol>
  );
}
