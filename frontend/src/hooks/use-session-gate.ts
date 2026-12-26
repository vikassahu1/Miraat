import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useCurrentSession, type SessionView } from "@/lib/api/queries";

const ROUTES: Record<SessionView["state"], string> = {
  consent: "/start",
  intake: "/check-in",
  refine: "/check-in",
  instrument: "/check-in/questionnaire",
  report: "/check-in/results",
  crisis: "/check-in/support",
  out_of_scope: "/check-in",
  abandoned: "/check-in",
};

/** The session for a screen that only fits one state. Any other state is sent where it belongs. */
export function useSessionGate(path: string) {
  const router = useRouter();
  const session = useCurrentSession();
  const target = session.data ? ROUTES[session.data.state] : undefined;
  const elsewhere = target !== undefined && target !== path;

  useEffect(() => {
    if (elsewhere) {
      router.replace(target);
    }
  }, [elsewhere, router, target]);

  return { session, ready: session.data !== undefined && !elsewhere };
}
