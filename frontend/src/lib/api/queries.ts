import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "./client";
import type { components } from "./schema";

export type SessionView = components["schemas"]["SessionView"];
export type Helpline = components["schemas"]["Helpline"];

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
