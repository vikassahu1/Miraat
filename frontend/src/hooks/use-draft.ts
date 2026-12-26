import { useState } from "react";

/** The unsent message, kept for this tab so that a refresh does not lose it. */
export function useDraft(sessionId: string) {
  const key = `miraat:draft:${sessionId}`;
  const [draft, setDraft] = useState(() => sessionStorage.getItem(key) ?? "");

  return {
    draft,
    write(text: string) {
      setDraft(text);
      sessionStorage.setItem(key, text);
    },
    /** Empties the box but keeps the stored copy until the message is known to have arrived. */
    hide: () => setDraft(""),
    forget: () => sessionStorage.removeItem(key),
  };
}
