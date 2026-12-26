import type { Metadata } from "next";
import Image from "next/image";

import { PipelineSteps } from "@/components/pipeline-steps";
import { Button } from "@/components/ui/button";
import { EVAL_REPORT_URL, REPOSITORY_URL } from "@/lib/links";
import lilacLake from "../../../public/images/lilac-lake.webp";

export const metadata: Metadata = { title: "About | Miraat" };

const SECTION = "mx-auto w-full max-w-6xl px-4 sm:px-6";
const HEADING = "text-4xl font-normal sm:text-5xl";

const FINDINGS = [
  { figure: "Every", text: "crisis case was sent to the helplines." },
  {
    figure: "29%",
    text: "of the other cases were sent there too. The target is 10%, so Miraat is still too careful.",
  },
  { figure: "55%", text: "of the 74 cases with a matching questionnaire got the right one." },
  {
    figure: "87%",
    text: "of follow-up questions were rated good by an AI judge. No person has checked that judge yet.",
  },
];

export default function AboutPage() {
  return (
    <div data-full-bleed>
      <section className={`${SECTION} grid items-center gap-12 py-14 sm:py-20 lg:grid-cols-2 lg:gap-20`}>
        <div className="flex flex-col gap-6 text-lg">
          <h1 className="text-5xl font-normal sm:text-6xl">A mirror for how you feel</h1>
          <p>
            Miraat is an Arabic and Urdu word for mirror. It helps you put words to how you have been feeling, and
            shows them back to you as a score you can understand.
          </p>
          <p>
            Good questionnaires for mental health already exist, but most people don&apos;t know
            which one to take. Miraat listens first and then picks one with you.
          </p>
        </div>
        <div className="relative aspect-[4/3] overflow-hidden rounded-2xl">
          <Image
            src={lilacLake}
            alt="A lilac evening sky and a line of trees, mirrored in calm water."
            fill
            preload
            sizes="(max-width: 1024px) 100vw, 36rem"
            className="object-cover"
          />
        </div>
      </section>

      <section className="bg-muted">
        <div className={`${SECTION} flex flex-col gap-14 py-20 sm:py-28`}>
          <h2 className={`${HEADING} max-w-2xl`}>What happens to your words</h2>
          <PipelineSteps />
        </div>
      </section>

      <section className="bg-lake text-lake-foreground">
        <div className={`${SECTION} flex flex-col gap-14 py-20 sm:py-28`}>
          <div className="flex max-w-2xl flex-col gap-4">
            <h2 className={HEADING}>How well it works today</h2>
            <p className="text-lg text-lake-muted">
              Miraat was tried on 120 made-up cases. An AI assistant wrote them, so they are not
              real people. Some results are good and some are not good enough yet.
            </p>
          </div>
          <dl className="flex flex-col gap-8">
            {FINDINGS.map(({ figure, text }) => (
              <div key={figure} className="grid gap-x-10 gap-y-1 md:grid-cols-[16rem_1fr] md:items-baseline">
                <dt className="text-5xl sm:text-6xl">{figure}</dt>
                <dd className="max-w-xl text-lg text-lake-muted">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className={`${SECTION} grid gap-10 py-20 sm:py-28 lg:grid-cols-2 lg:gap-20`}>
        <h2 className={HEADING}>What we don&apos;t know yet</h2>
        <div className="flex flex-col gap-5 text-lg">
          <p>
            Miraat has not been tested with patients or checked against a doctor&apos;s diagnosis.
            We can&apos;t say how safe it is for someone in a real crisis.
          </p>
          <p>
            Please see your result as a starting point for a conversation with someone you trust or
            with a professional.
          </p>
        </div>
      </section>

      <section className="bg-dawn">
        <div className={`${SECTION} flex flex-col gap-6 py-16 sm:py-20`}>
          <h2 className="text-3xl font-medium">Want to see how it is built?</h2>
          <p className="max-w-2xl text-lg">
            Miraat is a portfolio project with open code. The test report explains the method, the
            numbers and the weak spots in detail.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button size="lg" asChild>
              <a href={EVAL_REPORT_URL} rel="noreferrer">
                Read the test report
              </a>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <a href={REPOSITORY_URL} rel="noreferrer">
                View the code on GitHub
              </a>
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}
