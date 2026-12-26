"use client";

import { cn } from "cn";
import { useState } from "react";

const SAMPLES = [
  {
    feeling: "I feel low",
    messages: [
      { from: "you", text: "I have been feeling low for a few weeks. Nothing seems fun any more." },
      {
        from: "miraat",
        text: "Do you more often feel drained and slowed down, or tense and restless?",
      },
      { from: "you", text: "Drained. Even getting out of bed is hard." },
    ],
    questionnaire: "PHQ-9",
    about: "Nine questions about low mood over the last two weeks.",
  },
  {
    feeling: "I can't stop worrying",
    messages: [
      { from: "you", text: "My mind won't switch off. I worry all day and then I can't sleep." },
      {
        from: "miraat",
        text: "Is your worry about many everyday things, or mostly tied to something that happened?",
      },
      { from: "you", text: "Everyday things. Work, money, my parents." },
    ],
    questionnaire: "GAD-7",
    about: "Seven questions about worry over the last two weeks.",
  },
  {
    feeling: "I'm drinking more",
    messages: [
      { from: "you", text: "I have been drinking more than I want to, mostly on weeknights." },
      {
        from: "miraat",
        text: "How does your mood compare on days when you drink and days when you don't?",
      },
      { from: "you", text: "Better for an hour, then worse the next day." },
    ],
    questionnaire: "AUDIT",
    about: "Ten questions about drinking and how it affects you.",
  },
];

const STEP_DELAY_MS = 700;

export function SampleChat() {
  const [chosen, setChosen] = useState(0);
  const { messages, questionnaire, about } = SAMPLES[chosen];

  return (
    <div className="grid gap-10 lg:grid-cols-[1fr_1.35fr] lg:gap-16">
      <div className="flex flex-col gap-6">
        <h2 className="text-4xl font-normal sm:text-5xl">You talk. Miraat listens and asks.</h2>
        <p className="max-w-md text-lg text-muted-foreground">
          Pick a feeling to see an example. In a real check-in you use your own words.
        </p>
        <div role="group" aria-label="Pick an example" className="flex flex-wrap gap-2 lg:flex-col lg:items-start">
          {SAMPLES.map(({ feeling }, index) => (
            <button
              key={feeling}
              type="button"
              aria-pressed={index === chosen}
              onClick={() => setChosen(index)}
              className="min-h-12 rounded-full border border-input px-5 text-lg transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 aria-pressed:border-primary aria-pressed:bg-primary aria-pressed:text-primary-foreground"
            >
              {feeling}
            </button>
          ))}
        </div>
      </div>

      <div className="flex min-h-[30rem] flex-col gap-4 rounded-2xl bg-dawn p-5 sm:p-8">
        <p className="text-sm">Example conversation</p>
        <ul key={chosen} aria-live="polite" className="flex flex-1 flex-col gap-3 text-lg">
          {messages.map(({ from, text }, index) => (
            <li
              key={text}
              style={{ animationDelay: `${index * STEP_DELAY_MS}ms` }}
              className={cn(
                "max-w-[85%] animate-arrive rounded-xl px-5 py-3",
                from === "you" ? "self-end bg-primary text-primary-foreground" : "self-start bg-card",
              )}
            >
              <span className="sr-only">{from === "you" ? "You: " : "Miraat: "}</span>
              {text}
            </li>
          ))}
          <li
            style={{ animationDelay: `${messages.length * STEP_DELAY_MS}ms` }}
            className="mt-auto animate-arrive rounded-xl bg-card p-5"
          >
            <p className="text-muted-foreground">Miraat picks the questionnaire that fits</p>
            <p className="text-3xl font-medium">{questionnaire}</p>
            <p>{about}</p>
          </li>
        </ul>
      </div>
    </div>
  );
}
