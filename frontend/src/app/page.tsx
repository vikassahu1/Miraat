import Link from "next/link";

import { StartCheckIn } from "@/components/start-check-in";
import { Button } from "@/components/ui/button";
import { EVAL_REPORT_URL } from "@/lib/links";

const STEPS = [
  "Describe how you have been feeling, in your own words.",
  "Answer a few short follow-up questions.",
  "Fill in a standard questionnaire: PHQ-9 for low mood, GAD-7 for anxiety, PCL-5 for trauma or AUDIT for alcohol. You get your score and what it means.",
];

const PRIVACY = [
  "No account is needed. Without one, your session and result are deleted after 24 hours.",
  "Your messages and results are stored encrypted.",
  "If you save a result to an account, you can delete it at any time. It is removed after 180 days at most.",
];

export default function Home() {
  return (
    <div className="flex flex-col gap-16">
      <section className="flex max-w-2xl flex-col gap-6">
        <h1 className="text-4xl font-semibold text-balance">
          Find the right mental health questionnaire in a few minutes
        </h1>
        <p className="text-lg text-muted-foreground">
          Miraat asks a few questions, then gives you a standard screening questionnaire. It is a
          screening tool. It does not diagnose.
        </p>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
          <StartCheckIn />
          <Button size="lg" variant="outline" asChild>
            <Link href="#how-it-works">How it works</Link>
          </Button>
        </div>
      </section>

      <div className="grid gap-12 lg:grid-cols-2">
        <section id="how-it-works" className="flex scroll-mt-20 flex-col gap-4">
          <h2 className="text-2xl font-semibold">How it works</h2>
          <ol className="list-decimal space-y-3 pl-5 text-lg">
            {STEPS.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <p>
            <Link href="/about" className="text-primary underline underline-offset-4">
              See what happens at each step
            </Link>
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className="text-2xl font-semibold">Your privacy</h2>
          <ul className="list-disc space-y-3 pl-5 text-lg">
            {PRIVACY.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </section>
      </div>

      <section className="flex max-w-prose flex-col gap-3">
        <h2 className="text-2xl font-semibold">Built to be checked</h2>
        <p className="text-lg">
          Miraat is also a portfolio project. The evaluation report shows how it was tested and
          where it falls short.
        </p>
        <p>
          <a
            href={EVAL_REPORT_URL}
            rel="noreferrer"
            className="text-primary underline underline-offset-4"
          >
            Read the evaluation report
          </a>
        </p>
      </section>
    </div>
  );
}
