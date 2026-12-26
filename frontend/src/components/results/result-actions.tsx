import { Download } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { InlineError } from "@/components/inline-error";
import { StartCheckIn } from "@/components/start-check-in";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAccount, useDeleteResult, type ResultView } from "@/lib/api/queries";

export function ResultActions({ result }: { result: ResultView }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const account = useAccount();
  const deleteResult = useDeleteResult();
  const signedIn = account.data?.authenticated === true;

  const remove = () =>
    deleteResult.mutate(result.id, {
      onSuccess: () => {
        setConfirming(false);
        router.replace("/");
      },
    });

  return (
    <section aria-labelledby="actions-heading" className="flex flex-col gap-4">
      <h2 id="actions-heading" className="text-2xl font-semibold">
        What you can do with this
      </h2>
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
        <Button size="lg" asChild>
          <a href={`/api/results/${encodeURIComponent(result.id)}/pdf`} download>
            <Download aria-hidden />
            Download PDF
          </a>
        </Button>
        {account.isSuccess && !signedIn && (
          <Button size="lg" variant="outline" asChild>
            <Link href="/account?claim=1">Save to an account</Link>
          </Button>
        )}
        {signedIn && (
          <Button size="lg" variant="outline" onClick={() => setConfirming(true)}>
            Delete this result
          </Button>
        )}
        <StartCheckIn label="Start over" variant="outline" />
      </div>
      {account.isSuccess && !signedIn && (
        <p className="text-sm text-muted-foreground">
          Without an account, this result is deleted after 24 hours.
        </p>
      )}

      <Dialog open={confirming} onOpenChange={setConfirming}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete this result?</DialogTitle>
            <DialogDescription>
              It is removed from your account for good. A PDF you already downloaded stays with
              you.
            </DialogDescription>
          </DialogHeader>
          {deleteResult.isError && <InlineError message="The result was not deleted." onRetry={remove} />}
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirming(false)}>
              Keep it
            </Button>
            <Button variant="destructive" disabled={deleteResult.isPending} onClick={remove}>
              {deleteResult.isPending ? "Deleting..." : "Delete"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
