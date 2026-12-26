import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "./client";
import { watchStages, type Stage } from "./events";
import type { components } from "./schema";

export type SessionView = components["schemas"]["SessionView"];
export type Helpline = components["schemas"]["Helpline"];
export type Category = components["schemas"]["Category"];
export type TurnInput = components["schemas"]["TurnInput"];
export type TurnOutput = components["schemas"]["TurnOutput"];

const CURRENT_SESSION_KEY = ["sessions", "current"] as const;

export function useCurrentSession() {
  return useQuery({
    queryKey: CURRENT_SESSION_KEY,
    queryFn: () => apiFetch<SessionView>("/api/sessions/current"),
  });
}

export function useStartSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<SessionView>("/api/sessions", { method: "POST" }),
    onSuccess: (session) => queryClient.setQueryData(CURRENT_SESSION_KEY, session),
  });
}

export function useRecordConsent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (sessionId: string) =>
      apiFetch<SessionView>("/api/sessions/{session_id}/consent", {
        method: "POST",
        params: { session_id: sessionId },
      }),
    onSuccess: (session) => queryClient.setQueryData(CURRENT_SESSION_KEY, session),
  });
}

export function useHelplines() {
  return useQuery({
    queryKey: ["helplines"],
    queryFn: () => apiFetch<Helpline[]>("/api/helplines"),
    staleTime: Infinity,
  });
}

export type Turn = {
  sessionId: string;
  /** Sent again on a retry, so the server never counts a turn twice. */
  key: string;
  body: TurnInput;
};

export function useSendTurn(onStage: (stage: Stage | null) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ sessionId, key, body }: Turn) => {
      onStage(null);
      const stopWatching = await watchStages(sessionId, onStage);
      try {
        return await apiFetch<TurnOutput>("/api/sessions/{session_id}/turns", {
          method: "POST",
          params: { session_id: sessionId },
          headers: { "Idempotency-Key": key },
          body,
        });
      } finally {
        stopWatching();
      }
    },
    // Returned so the turn stays pending until the new transcript has arrived.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CURRENT_SESSION_KEY }),
  });
}
