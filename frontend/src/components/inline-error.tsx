import { Button } from "@/components/ui/button";

type InlineErrorProps = {
  message?: string;
  onRetry: () => void;
};

export function InlineError({
  message = "That did not work. Check your connection and try again.",
  onRetry,
}: InlineErrorProps) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 text-sm text-destructive">
      <p>{message}</p>
      <Button variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
