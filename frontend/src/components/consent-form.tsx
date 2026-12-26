"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { Callout } from "@/components/callout";
import { InlineError } from "@/components/inline-error";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api/client";
import { useCurrentSession, useRecordConsent } from "@/lib/api/queries";

const SECTIONS = [
  {
    title: "What happens",
    points: [
      "You describe how you have been feeling, in your own words.",
      "Miraat asks a few short follow-up questions, up to six.",
      "It then gives you a standard questionnaire and your score. This is not a diagnosis.",
      "To understand your words and write questions, Miraat sends your messages to a Google Gemini model.",
    ],
  },
  {
    title: "What we store, and for how long",
    points: [
      "Your messages and results are stored encrypted.",
      "Without an account, your session and result are deleted after 24 hours.",
      "If you save a result to an account, it stays until you delete it, and for 180 days at most.",
      "Technical logs hold no message text and are deleted after 30 days.",
    ],
  },
  {
    title: "What this is not",
    points: [
      "It does not diagnose any condition.",
      "It is not crisis care or a replacement for a doctor or therapist.",
    ],
  },
];

export function ConsentForm() {
  const router = useRouter();
  const agreementId = useId();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [agreed, setAgreed] = useState(false);
  const session = useCurrentSession();
  const recordConsent = useRecordConsent();

  const alreadyConsented = session.data !== undefined && session.data.state !== "consent";
  const consentIsDone =
    recordConsent.error instanceof ApiError && recordConsent.error.status === 409;

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    if (alreadyConsented || consentIsDone) {
      router.replace("/check-in");
    }
  }, [alreadyConsented, consentIsDone, router]);

  const submit = () => {
    if (session.data) {
      recordConsent.mutate(session.data.id, { onSuccess: () => router.push("/check-in") });
    }
  };

  return (
    <div className="flex max-w-prose flex-col gap-8">
      <h1 ref={headingRef} tabIndex={-1} className="text-4xl font-normal sm:text-5xl outline-none">
        Before you start
      </h1>

      {SECTIONS.map(({ title, points }) => (
        <section key={title} className="flex flex-col gap-2">
          <h2 className="text-2xl font-medium">{title}</h2>
          <ul className="list-disc space-y-1 pl-5 text-lg">
            {points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </section>
      ))}

      <Callout>
        If you are in danger right now, use <strong>Get help now</strong> at the top of this page.
      </Callout>

      {session.isPending || alreadyConsented ? (
        <div role="status" aria-label="Loading" className="flex flex-col gap-3">
          <Skeleton className="h-6 w-2/3" />
          <Skeleton className="h-12 w-40" />
        </div>
      ) : session.isError ? (
        <InlineError onRetry={() => session.refetch()} />
      ) : (
        <div className="sticky bottom-0 -mx-4 flex flex-col gap-4 border-t bg-background px-4 py-4 sm:static sm:mx-0 sm:border-0 sm:p-0">
          <div className="flex items-start gap-3">
            <Checkbox
              id={agreementId}
              checked={agreed}
              onCheckedChange={(checked) => setAgreed(checked === true)}
              className="mt-1"
            />
            <label htmlFor={agreementId} className="text-lg">
              I have read this and want to continue.
            </label>
          </div>
          {recordConsent.isError && !consentIsDone && <InlineError onRetry={submit} />}
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button size="lg" onClick={submit} disabled={!agreed || recordConsent.isPending}>
              {recordConsent.isPending ? "Saving..." : "Continue"}
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="/">No thanks</Link>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
