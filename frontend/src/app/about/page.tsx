import type { Metadata } from "next";

import { PipelineSteps } from "@/components/pipeline-steps";
import { EVAL_REPORT_URL, REPOSITORY_URL } from "@/lib/links";

export const metadata: Metadata = { title: "How it works | Miraat" };

const LINK_CLASS = "text-primary underline underline-offset-4";

export default function AboutPage() {
  return (
    <div className="flex max-w-prose flex-col gap-10">
      <div className="flex flex-col gap-3">
        <h1 className="text-3xl font-semibold">How Miraat works</h1>
        <p className="text-lg text-muted-foreground">
          A language model reads and writes. Plain code makes every decision that matters:
          crisis handling, scoring and when to stop.
        </p>
      </div>

      <section className="flex flex-col gap-4">
        <h2 className="text-2xl font-semibold">The steps</h2>
        <PipelineSteps />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-2xl font-semibold">What has been tested</h2>
        <p>
          Miraat was run on 120 made-up test cases, written by an AI assistant and not by real
          people. The numbers below are from that run.
        </p>
        <ul className="list-disc space-y-2 pl-5">
          <li>Every crisis case was sent to the crisis reply.</li>
          <li>
            It also sent 29% of cases that were not crises to the crisis reply. The target is 10%,
            so it is too cautious.
          </li>
          <li>It picked the right questionnaire in 55% of the 74 cases that have one.</li>
          <li>
            A language model rated 87% of the follow-up questions as good. That judge has not yet
            been checked against a person.
          </li>
        </ul>
        <p>
          <a href={EVAL_REPORT_URL} rel="noreferrer" className={LINK_CLASS}>
            Read the full evaluation report
          </a>
        </p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-2xl font-semibold">What has not been tested</h2>
        <p>
          This does not establish clinical validity, sensitivity or specificity against clinical
          diagnosis, or safety for real users in crisis. It shows technical behaviour on a
          synthetic dataset reviewed by its author.
        </p>
      </section>

      <p>
        The code is open.{" "}
        <a href={REPOSITORY_URL} rel="noreferrer" className={LINK_CLASS}>
          View Miraat on GitHub
        </a>
      </p>
    </div>
  );
}
