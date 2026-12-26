"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { InlineError } from "@/components/inline-error";
import { ProgressBar } from "@/components/questionnaire/progress-bar";
import { QuestionCard } from "@/components/questionnaire/question-card";
import { ReviewList } from "@/components/questionnaire/review-list";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useSessionGate } from "@/hooks/use-session-gate";
import {
  useQuestionnaire,
  useSaveAnswer,
  useSubmitQuestionnaire,
  type Questionnaire as QuestionnaireData,
} from "@/lib/api/queries";

function Flow({ sessionId, questionnaire }: { sessionId: string; questionnaire: QuestionnaireData }) {
  const router = useRouter();
  const { items, stem, name } = questionnaire;
  const [answers, setAnswers] = useState<Record<string, number>>(() =>
    Object.fromEntries(items.flatMap(({ id, answer }) => (answer === null ? [] : [[id, answer]]))),
  );
  // After a refresh, carry on at the first question without an answer.
  const [position, setPosition] = useState(() => {
    const unanswered = items.findIndex(({ id }) => answers[id] === undefined);
    return unanswered === -1 ? items.length : unanswered;
  });
  const saveAnswer = useSaveAnswer(sessionId);
  const submit = useSubmitQuestionnaire(sessionId);

  const item = items[position];
  const saveFailed = saveAnswer.isError;
  const answeredAll = items.every(({ id }) => answers[id] !== undefined);

  const select = (score: number) => {
    setAnswers((current) => ({ ...current, [item.id]: score }));
    saveAnswer.mutate({ itemId: item.id, value: score });
  };
  const next = () => {
    if (answers[item.id] !== undefined && !saveAnswer.isPending && !saveFailed) {
      setPosition(position + 1);
    }
  };
  const finish = () => submit.mutate(undefined, { onSuccess: () => router.push("/check-in/results") });

  return (
    <div className="mx-auto flex w-full max-w-prose flex-col gap-6">
      <h1 className="sr-only">{name}</h1>

      {item ? (
        <>
          <ProgressBar current={position + 1} total={items.length} />
          <QuestionCard
            key={item.id}
            stem={stem}
            item={item}
            value={answers[item.id]}
            onSelect={select}
            onNext={next}
          />
          {saveFailed && (
            <InlineError
              message="Your answer was not saved."
              onRetry={() => saveAnswer.variables && saveAnswer.mutate(saveAnswer.variables)}
            />
          )}
          <div className="flex justify-between gap-3">
            <Button
              variant="outline"
              size="lg"
              disabled={position === 0}
              onClick={() => setPosition(position - 1)}
            >
              Back
            </Button>
            <Button
              size="lg"
              disabled={answers[item.id] === undefined || saveAnswer.isPending || saveFailed}
              onClick={next}
            >
              {position === items.length - 1 ? "Review answers" : "Next"}
            </Button>
          </div>
        </>
      ) : (
        <>
          <h2 className="text-4xl font-normal sm:text-5xl">Check your answers</h2>
          <p className="text-muted-foreground">{stem}</p>
          <ReviewList items={items} answers={answers} onChange={setPosition} />
          {submit.isError && (
            <InlineError message="Your answers were not sent." onRetry={finish} />
          )}
          <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
            {submit.isPending ? "Working out your result..." : ""}
          </p>
          <div className="flex justify-between gap-3">
            <Button variant="outline" size="lg" onClick={() => setPosition(items.length - 1)}>
              Back
            </Button>
            <Button size="lg" disabled={!answeredAll || submit.isPending} onClick={finish}>
              See my result
            </Button>
          </div>
        </>
      )}

      <p className="text-sm text-muted-foreground">Questionnaire: {name}</p>
    </div>
  );
}

export function Questionnaire() {
  const { session, ready } = useSessionGate("/check-in/questionnaire");
  const questionnaire = useQuestionnaire(ready ? session.data?.id : undefined);

  if (ready && questionnaire.data && session.data) {
    return <Flow sessionId={session.data.id} questionnaire={questionnaire.data} />;
  }
  if (session.isError) {
    return <InlineError onRetry={() => session.refetch()} />;
  }
  if (questionnaire.isError) {
    return <InlineError onRetry={() => questionnaire.refetch()} />;
  }
  return (
    <div role="status" aria-label="Loading the questionnaire" className="flex flex-col gap-3">
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-8 w-3/4" />
      <Skeleton className="h-14 w-full" />
      <Skeleton className="h-14 w-full" />
    </div>
  );
}
