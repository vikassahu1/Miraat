"use client";

import Link from "next/link";
import { useState } from "react";

import { Callout } from "@/components/callout";
import { Composer } from "@/components/check-in/composer";
import { MessageList } from "@/components/check-in/message-list";
import { StageProgress } from "@/components/check-in/stage-progress";
import { InlineError } from "@/components/inline-error";
import { StartCheckIn } from "@/components/start-check-in";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { useDraft } from "@/hooks/use-draft";
import { ApiError } from "@/lib/api/client";
import type { Stage } from "@/lib/api/events";
import { useSendTurn, type Category, type SessionView, type TurnInput } from "@/lib/api/queries";

const STATUS: Record<Stage, string> = {
  safety: "Checking in on safety...",
  understanding: "Understanding what you shared...",
  writing: "Writing the next question...",
};

const STARTERS = [
  "I have been feeling low for a few weeks.",
  "I can't stop worrying about things.",
  "I have been drinking more than I want to.",
];

const CHOICE_LABELS: Partial<Record<Category, string>> = {
  depression: "Low mood",
  anxiety: "Worry and anxiety",
  trauma: "A distressing event",
  alcohol: "Alcohol use",
};

const DECLINE_TEXT = "I'd rather not answer that.";

export function Conversation({ session }: { session: SessionView }) {
  const [stage, setStage] = useState<Stage | null>(null);
  const { draft, write, hide, forget } = useDraft(session.id);
  const turn = useSendTurn(setStage);
  const [turnsWhenSent, setTurnsWhenSent] = useState(0);

  const send = (body: TurnInput) => {
    setTurnsWhenSent(session.turns.length);
    turn.mutate({ sessionId: session.id, key: crypto.randomUUID(), body }, { onSuccess: forget });
  };
  const sendMessage = (text: string) => {
    hide();
    send({ text });
  };
  const retry = () => {
    if (turn.variables) {
      turn.mutate(turn.variables, { onSuccess: forget });
    }
  };

  const open = session.state === "intake" || session.state === "refine";
  // The new transcript can arrive while the turn still counts as pending.
  const inTranscript = session.turns.length > turnsWhenSent;
  const unsent =
    (turn.isPending || turn.isError) && !inTranscript ? turn.variables?.body.text : undefined;
  const messages = unsent ? [...session.turns, { role: "user", content: unsent }] : session.turns;
  const offeringChoice = session.choices.length > 0;
  const askingQuestion =
    session.state === "refine" && !offeringChoice && messages.at(-1)?.role === "assistant";
  // A 409 means the session moved on elsewhere, so sending the same turn again cannot work.
  const stale = turn.error instanceof ApiError && turn.error.status === 409;

  return (
    <div className="mx-auto flex w-full max-w-[45rem] flex-col gap-6">
      <h1 className="sr-only">Check-in</h1>
      <StageProgress session={session} />

      {session.state === "intake" && messages.length === 0 && (
        <div className="flex flex-col gap-4 py-6">
          <p className="text-4xl text-balance sm:text-5xl">How have you been feeling lately?</p>
          <p className="text-lg text-muted-foreground">Write as much or as little as you like.</p>
          <ul aria-label="Ways to start" className="flex flex-col items-start gap-2">
            {STARTERS.map((starter) => (
              <li key={starter}>
                <Button
                  variant="outline"
                  className="h-auto min-h-12 rounded-xl px-5 py-2.5 text-left text-base whitespace-normal"
                  onClick={() => write(starter)}
                >
                  {starter}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <MessageList messages={messages} />

      {askingQuestion && (
        <Accordion type="single" collapsible>
          <AccordionItem value="why">
            <AccordionTrigger>Why this question?</AccordionTrigger>
            <AccordionContent>
              Miraat asks follow-up questions to work out which standard questionnaire fits what you
              described. Your answers are not a diagnosis.
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      )}

      <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
        {turn.isPending ? (stage ? STATUS[stage] : "Sending...") : ""}
      </p>

      {turn.data?.resources_banner && (
        <Callout>
          We could not run every safety check on that message. If you are in danger, use{" "}
          <Link href="/help" className="underline underline-offset-4">
            Get help now
          </Link>
          .
        </Callout>
      )}
      {turn.data?.degraded && (
        <Callout>Miraat is using simpler questions for the rest of this check-in.</Callout>
      )}

      {turn.isError &&
        (stale ? (
          <InlineError
            message="This check-in changed somewhere else."
            onRetry={() => window.location.reload()}
          />
        ) : (
          <InlineError message="Your message was not sent." onRetry={retry} />
        ))}

      {offeringChoice && (
        <div role="group" aria-label="Choose one" className="flex flex-col gap-3 sm:flex-row">
          {session.choices.map((choice) => (
            <Button
              key={choice}
              size="lg"
              variant="outline"
              disabled={turn.isPending}
              onClick={() => send({ choice })}
            >
              {CHOICE_LABELS[choice] ?? choice}
            </Button>
          ))}
        </div>
      )}

      {session.state === "instrument" && (
        <Button size="lg" asChild>
          <Link href="/check-in/questionnaire">Continue to the questionnaire</Link>
        </Button>
      )}
      {session.state === "report" && (
        <Button size="lg" asChild>
          <Link href="/check-in/results">See your result</Link>
        </Button>
      )}
      {session.state === "out_of_scope" && (
        <Button size="lg" variant="outline" asChild>
          <Link href="/help">Find someone to talk to</Link>
        </Button>
      )}
      {session.state === "abandoned" && <p>This check-in has expired.</p>}
      {(session.state === "out_of_scope" || session.state === "abandoned") && <StartCheckIn />}

      {open && !offeringChoice && (
        <div className="sticky bottom-0 -mx-4 flex flex-col gap-2 border-t bg-background px-4 py-3">
          <Composer
            value={draft}
            disabled={turn.isPending}
            onChange={write}
            onSend={sendMessage}
          />
          {session.state === "refine" && (
            <Button
              variant="link"
              className="self-start px-0"
              disabled={turn.isPending}
              onClick={() => sendMessage(DECLINE_TEXT)}
            >
              I&apos;d rather not answer
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
