import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "./client";
import { watchStages, type Stage } from "./events";
import type { components } from "./schema";

export type SessionView = components["schemas"]["SessionView"];
export type Helpline = components["schemas"]["Helpline"];
export type Category = components["schemas"]["Category"];
export type TurnInput = components["schemas"]["TurnInput"];
export type TurnOutput = components["schemas"]["TurnOutput"];
export type Questionnaire = components["schemas"]["QuestionnaireView"];
export type QuestionnaireItem = components["schemas"]["ItemView"];
export type ResultView = components["schemas"]["ResultView"];
export type ResultSummary = components["schemas"]["ResultSummary"];
export type Credentials = components["schemas"]["LoginRequest"];

const CURRENT_SESSION_KEY = ["sessions", "current"] as const;
const SAVED_RESULTS_KEY = ["me", "results"] as const;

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

export function useQuestionnaire(sessionId: string | undefined) {
  return useQuery({
    queryKey: ["questionnaire", sessionId],
    queryFn: () =>
      apiFetch<Questionnaire>("/api/sessions/{session_id}/questionnaire", {
        params: { session_id: sessionId ?? "" },
      }),
    enabled: sessionId !== undefined,
    staleTime: Infinity,
  });
}

export function useSaveAnswer(sessionId: string) {
  return useMutation({
    mutationFn: ({ itemId, value }: { itemId: string; value: number }) =>
      apiFetch("/api/sessions/{session_id}/questionnaire/items/{item_id}", {
        method: "PUT",
        params: { session_id: sessionId, item_id: itemId },
        body: { value },
      }),
  });
}

export function useSubmitQuestionnaire(sessionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<ResultView>("/api/sessions/{session_id}/questionnaire/submit", {
        method: "POST",
        params: { session_id: sessionId },
      }),
    onSuccess: async (result) => {
      queryClient.setQueryData(["results", result.id], result);
      await queryClient.invalidateQueries({ queryKey: CURRENT_SESSION_KEY });
    },
  });
}

export function useResult(resultId: string | null) {
  return useQuery({
    queryKey: ["results", resultId],
    queryFn: () =>
      apiFetch<ResultView>("/api/results/{result_id}", { params: { result_id: resultId ?? "" } }),
    enabled: resultId !== null,
  });
}

export function useAccount() {
  return useQuery({
    queryKey: ["account"],
    queryFn: () => apiFetch<components["schemas"]["AccountStatus"]>("/api/auth/me"),
  });
}

export function useDeleteResult() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (resultId: string) =>
      apiFetch("/api/me/results/{result_id}", {
        method: "DELETE",
        params: { result_id: resultId },
      }),
    onSuccess: async (_, resultId) => {
      queryClient.removeQueries({ queryKey: ["results", resultId] });
      await queryClient.invalidateQueries({ queryKey: SAVED_RESULTS_KEY });
    },
  });
}

export function useSignUp() {
  return useAuthMutation("/api/auth/signup");
}

export function useSignIn() {
  return useAuthMutation("/api/auth/login");
}

function useAuthMutation(path: "/api/auth/signup" | "/api/auth/login") {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (credentials: Credentials) =>
      apiFetch<components["schemas"]["AccountStatus"]>(path, {
        method: "POST",
        body: credentials,
      }),
    // The session is carried over to the account, so everything cached may have changed.
    onSuccess: () => queryClient.invalidateQueries(),
  });
}

export function useSignOut() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch("/api/auth/logout", { method: "POST" }),
    onSuccess: () => queryClient.clear(),
  });
}

export function useSavedResults(enabled: boolean) {
  return useQuery({
    queryKey: SAVED_RESULTS_KEY,
    queryFn: () => apiFetch<ResultSummary[]>("/api/me/results"),
    enabled,
  });
}

export function useDeleteAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch("/api/me", { method: "DELETE" }),
    onSuccess: () => queryClient.clear(),
  });
}
