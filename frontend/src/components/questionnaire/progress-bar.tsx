type ProgressBarProps = { current: number; total: number };

export function ProgressBar({ current, total }: ProgressBarProps) {
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm">
        Question {current} of {total}
      </p>
      <div
        role="progressbar"
        aria-label="Questionnaire progress"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={current}
        className="h-2 rounded-full bg-muted"
      >
        <div
          className="h-full rounded-full bg-primary transition-[width] duration-slow"
          style={{ width: `${(current / total) * 100}%` }}
        />
      </div>
    </div>
  );
}
