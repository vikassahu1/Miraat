import Image from "next/image";
import Link from "next/link";

import { Hero } from "@/components/landing/hero";
import { SampleChat } from "@/components/landing/sample-chat";
import { ScoreExplorer } from "@/components/landing/score-explorer";
import { StartCheckIn } from "@/components/start-check-in";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import journal from "../../public/images/journal.webp";
import lilacLake from "../../public/images/lilac-lake.webp";
import mirrorLake from "../../public/images/mirror-lake.webp";

const SECTION = "mx-auto w-full max-w-6xl px-4 sm:px-6";
const HEADING = "text-4xl font-normal sm:text-5xl";

const STEPS = [
  {
    title: "Say how you feel",
    text: "Write as much or as little as you like. There are no wrong answers.",
  },
  {
    title: "Answer a few questions",
    text: "Miraat asks up to six short questions, so it can tell which questionnaire fits. You can skip any of them.",
  },
  {
    title: "See your result",
    text: "You fill in the questionnaire and get your score, what it means and what you could do next.",
  },
];

const AREAS = [
  {
    name: "Low mood",
    questionnaire: "PHQ-9",
    text: "Feeling down, tired or not enjoying things. Nine questions about the last two weeks.",
  },
  {
    name: "Worry",
    questionnaire: "GAD-7",
    text: "Feeling nervous or on edge, or not being able to relax. Seven questions about the last two weeks.",
  },
  {
    name: "A distressing event",
    questionnaire: "PCL-5",
    text: "Something that happened and still affects you. Twenty questions about the past month.",
  },
  {
    name: "Alcohol",
    questionnaire: "AUDIT",
    text: "How much you drink and how it affects your life. Ten questions.",
  },
];

const QUESTIONS = [
  {
    question: "Is this a diagnosis?",
    answer:
      "No. A score shows how your answers compare with set ranges. Only a doctor or another trained professional can diagnose you. You can take your result with you as a PDF.",
  },
  {
    question: "Do I need an account?",
    answer:
      "No. You only need one if you want to save a result and look at it again later.",
  },
  {
    question: "Am I talking to a person?",
    answer:
      "No. Miraat uses a Google Gemini AI model to understand your words and to write follow-up questions. The questionnaires and the scoring are not written by AI.",
  },
  {
    question: "What if I am in crisis?",
    answer:
      "Please don't wait for a result. Use Get help now at the top of any page to find a number to call. If your messages suggest you may be in danger, Miraat stops the check-in and shows you those numbers.",
  },
  {
    question: "What if nothing here fits me?",
    answer:
      "Miraat covers four areas, and life is wider than that. If your words point somewhere else, it tells you so and shows you where to find someone to talk to.",
  },
];

export default function Home() {
  return (
    <div data-full-bleed>
      <Hero />

      <section className={`${SECTION} py-20 sm:py-28`}>
        <SampleChat />
      </section>

      <section id="how-it-works" className="scroll-mt-18 bg-muted">
        <div className={`${SECTION} grid items-center gap-12 py-20 sm:py-28 lg:grid-cols-2 lg:gap-20`}>
          <div className="relative aspect-[5/4] overflow-hidden rounded-2xl lg:order-last lg:aspect-square">
            <Image
              src={journal}
              alt="A person sitting with a yellow notebook on their lap and a pen in their hand."
              fill
              sizes="(max-width: 1024px) 100vw, 36rem"
              className="drift object-cover"
            />
          </div>
          <div className="flex flex-col gap-10">
            <h2 className={HEADING}>How a check-in works</h2>
            <ol className="flex flex-col gap-8">
              {STEPS.map(({ title, text }) => (
                <li key={title} className="flex flex-col gap-1">
                  <h3 className="text-2xl font-medium">{title}</h3>
                  <p className="text-lg text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section id="what-it-covers" className="scroll-mt-18 bg-lake text-lake-foreground">
        <div className={`${SECTION} flex flex-col gap-14 py-20 sm:py-28`}>
          <div className="flex max-w-2xl flex-col gap-4">
            <h2 className={HEADING}>Four things you can check</h2>
            <p className="text-lg text-lake-muted">
              Each one has its own published questionnaire. Miraat uses the original questions and
              scoring, word for word.
            </p>
          </div>
          <dl className="flex flex-col gap-10">
            {AREAS.map(({ name, questionnaire, text }) => (
              <div key={name} className="grid gap-x-10 gap-y-2 md:grid-cols-[1.3fr_1fr] md:items-baseline">
                <dt className="text-4xl sm:text-6xl">{name}</dt>
                <dd className="text-lg text-lake-muted">
                  <span className="font-semibold text-lake-foreground">{questionnaire}.</span> {text}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className={`${SECTION} flex flex-col gap-14 py-20 sm:py-28`}>
        <div className="flex max-w-2xl flex-col gap-4">
          <h2 className={HEADING}>A number that makes sense</h2>
          <p className="text-lg text-muted-foreground">
            Your result tells you which range your answers fall in, in plain words.
          </p>
        </div>
        <ScoreExplorer />
      </section>

      <section className="bg-dawn">
        <div className={`${SECTION} grid gap-12 py-20 sm:py-28 lg:grid-cols-[1.5fr_1fr] lg:gap-20`}>
          <h2 className="text-5xl font-normal sm:text-7xl">Gone in 24 hours, unless you save it</h2>
          <div className="flex flex-col gap-5 text-lg">
            <p>
              Without an account, your check-in and your result are deleted after a day. Your
              messages and results are encrypted when they are stored.
            </p>
            <p>
              If you save a result, you can delete it whenever you want. After 180 days it is
              deleted for you.
            </p>
            <p>
              Your messages go to a Google Gemini model, so it can understand them. Please leave out
              names and other details that could identify you.
            </p>
          </div>
        </div>
      </section>

      <section id="about" className="scroll-mt-18">
        <div className={`${SECTION} grid items-center gap-12 py-20 sm:py-28 lg:grid-cols-2 lg:gap-20`}>
          <div className="relative aspect-[4/3] overflow-hidden rounded-2xl">
            <Image
              src={lilacLake}
              alt="A lilac evening sky and a line of trees, mirrored in calm water."
              fill
              sizes="(max-width: 1024px) 100vw, 36rem"
              className="drift object-cover"
            />
          </div>
          <div className="flex flex-col gap-5 text-lg">
            <h2 className={HEADING}>Miraat means mirror</h2>
            <p>
              It can be hard to know whether what you feel is a bad week or something more. A mirror
              doesn&apos;t judge or fix anything. It helps you look.
            </p>
            <p>
              Doctors and researchers already use good questionnaires for this. The hard part is
              knowing which one to pick. Miraat starts with your own words and takes you there.
            </p>
            <p>
              <Link href="/about" className="text-primary underline underline-offset-4">
                More about Miraat and how it was tested
              </Link>
            </p>
          </div>
        </div>
      </section>

      <section className="bg-muted">
        <div className={`${SECTION} flex flex-col gap-6 py-16 sm:flex-row sm:items-center sm:justify-between`}>
          <div className="flex max-w-2xl flex-col gap-2">
            <h2 className="text-3xl font-medium">Need to talk to someone now?</h2>
            <p className="text-lg text-muted-foreground">
              You don&apos;t have to finish a check-in first. These helplines are free to contact.
            </p>
          </div>
          <Button size="lg" asChild>
            <Link href="/help">See the helplines</Link>
          </Button>
        </div>
      </section>

      <section className={`${SECTION} grid gap-10 py-20 sm:py-28 lg:grid-cols-[1fr_1.5fr]`}>
        <h2 className={HEADING}>Good to know before you start</h2>
        <Accordion type="single" collapsible defaultValue={QUESTIONS[0].question}>
          {QUESTIONS.map(({ question, answer }) => (
            <AccordionItem key={question} value={question}>
              <AccordionTrigger className="py-5 text-xl">{question}</AccordionTrigger>
              <AccordionContent className="max-w-prose pb-6 text-lg text-muted-foreground">
                {answer}
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </section>

      {/* The same lake as the hero, now looking down at the calm water and the canoes. */}
      <section className="relative h-[38rem] overflow-hidden bg-sky text-ink lg:h-[44rem] [--photo:max(100vw,66rem)]">
        <div className="absolute bottom-0 left-[calc((100vw-var(--photo))*0.4)] aspect-[4/3] w-(--photo)">
          <Image src={mirrorLake} alt="" fill sizes="(max-width: 640px) 200vw, 100vw" />
        </div>
        <div className={`${SECTION} absolute inset-x-0 bottom-10 flex flex-col items-start gap-5 lg:bottom-20`}>
          <h2 className="max-w-60 text-4xl font-normal sm:max-w-md sm:text-6xl">
            Take a few quiet minutes
          </h2>
          <StartCheckIn label="Begin now" className="bg-ink text-sky hover:bg-ink/85" />
        </div>
      </section>
    </div>
  );
}
