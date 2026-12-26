import type { ResultView } from "@/lib/api/queries";

export function ScoreCard({ result }: { result: ResultView }) {
  const { instrument_name, score, max_score, band } = result;

  return (
    <section aria-labelledby="score-heading" className="flex flex-col gap-5 rounded-2xl bg-dawn p-6 sm:p-10">
      <h2 id="score-heading" className="text-lg text-muted-foreground">
        {instrument_name}
      </h2>
      <p className="text-7xl">
        {score} <span className="text-2xl text-muted-foreground">out of {max_score}</span>
      </p>
      <p className="text-2xl">
        Your answers fall in the <strong className="font-semibold">{band}</strong> range.
      </p>
      <div className="flex flex-col gap-1">
        <div
          role="img"
          aria-label={`Score ${score} on a scale from 0 to ${max_score}`}
          className="relative h-3 rounded-full bg-card"
        >
          <span
            className="absolute top-1/2 size-7 -translate-x-1/2 -translate-y-1/2 rounded-full border-4 border-card bg-primary"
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
