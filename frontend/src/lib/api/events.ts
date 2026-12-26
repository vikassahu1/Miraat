export type Stage = "safety" | "understanding" | "writing";

const STAGES: Stage[] = ["safety", "understanding", "writing"];
// The proxy sends no headers until the first event, so waiting for them is kept short.
const OPEN_TIMEOUT_MS = 300;

/**
 * Follows the stages of the next turn. Resolves once the stream is open, or after a short wait,
 * so a turn is not held back by it. Call the returned function to close the stream.
 */
export async function watchStages(
  sessionId: string,
  onStage: (stage: Stage) => void,
): Promise<() => void> {
  const source = new EventSource(`/api/sessions/${encodeURIComponent(sessionId)}/events`);
  for (const stage of STAGES) {
    source.addEventListener(stage, () => onStage(stage));
  }
  // Without this the browser reconnects once the server ends the stream.
  source.addEventListener("done", () => source.close());
  await new Promise<void>((resolve) => {
    source.onopen = () => resolve();
    source.onerror = () => {
      source.close();
      resolve();
    };
    setTimeout(resolve, OPEN_TIMEOUT_MS);
  });
  return () => source.close();
}
