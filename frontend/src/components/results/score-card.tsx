import type { ResultView } from "@/lib/api/queries";

export function ScoreCard({ result }: { result: ResultView }) {
  const { instrument_name, score, max_score, band } = result;

  return (
    <section aria-labelledby="score-heading" className="flex flex-col gap-4 rounded-lg border bg-card p-6">
      <h2 id="score-heading" className="text-lg text-muted-foreground">
        {instrument_name}
      </h2>
      <p className="text-4xl font-semibold">
        {score} <span className="text-lg font-normal text-muted-foreground">out of {max_score}</span>
      </p>
      <p className="text-xl">
        Your answers fall in the <strong className="font-semibold">{band}</strong> range.
      </p>
      <div className="flex flex-col gap-1">
        <div
          role="img"
          aria-label={`Score ${score} on a scale from 0 to ${max_score}`}
          className="relative h-3 rounded-full bg-muted"
        >
          <span
            className="absolute top-1/2 size-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background bg-primary"
            style={{ left: `${(score / max_score) * 100}%` }}
          />
        </div>
        <div aria-hidden className="flex justify-between text-sm text-muted-foreground">
          <span>0</span>
          <span>{max_score}</span>
        </div>
      </div>
    </section>
  );
}
