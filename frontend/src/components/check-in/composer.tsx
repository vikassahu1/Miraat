import { useId, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

// The API refuses longer messages.
const MAX_INPUT_CHARS = 2000;

type ComposerProps = {
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
  onSend: (text: string) => void;
};

export function Composer({ value, disabled, onChange, onSend }: ComposerProps) {
  const inputId = useId();
  const hintId = useId();
  const text = value.trim();

  const send = () => {
    if (text && !disabled) {
      onSend(text);
    }
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    send();
  };
  const sendOnEnter = (event: KeyboardEvent) => {
    // Enter also confirms a word while an input method is composing it.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-2">
      <label htmlFor={inputId} className="sr-only">
        Your message
      </label>
      <Textarea
        id={inputId}
        aria-describedby={hintId}
        value={value}
        maxLength={MAX_INPUT_CHARS}
        disabled={disabled}
        placeholder="Write in your own words"
        className="max-h-40 min-h-20 rounded-xl bg-card px-4 py-3 md:text-base"
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={sendOnEnter}
      />
      <div className="flex items-center justify-between gap-3">
        <p id={hintId} className="text-sm text-muted-foreground">
          {value.length} of {MAX_INPUT_CHARS}.{" "}
          <span className="pointer-coarse:hidden">Shift and Enter for a new line.</span>
        </p>
        <Button type="submit" disabled={disabled || !text}>
          Send
        </Button>
      </div>
    </form>
  );
}
