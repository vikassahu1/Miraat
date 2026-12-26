import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDeleteAccount } from "@/lib/api/queries";

const CONFIRM_WORD = "delete";

export function DataSettings() {
  const router = useRouter();
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const deleteAccount = useDeleteAccount();

  const close = () => {
    setOpen(false);
    setTyped("");
    deleteAccount.reset();
  };

  return (
    <section aria-labelledby="data-heading" className="flex flex-col gap-4">
      <h2 id="data-heading" className="text-2xl font-semibold">
        Your data
      </h2>
      <div className="flex flex-col gap-3 sm:flex-row">
        <Button variant="outline" size="lg" asChild>
          <a href="/api/me/export" download="miraat-data.json">
            Export my data
          </a>
        </Button>
        <Button variant="outline" size="lg" onClick={() => setOpen(true)}>
          Delete all my data
        </Button>
      </div>
      <ConfirmDialog
        open={open}
        title="Delete all your data?"
        description="Your account, saved results and conversations are removed for good. This cannot be undone."
        confirmLabel="Delete everything"
        pendingLabel="Deleting..."
        pending={deleteAccount.isPending}
        failed={deleteAccount.isError}
        canConfirm={typed.trim().toLowerCase() === CONFIRM_WORD}
        onConfirm={() => deleteAccount.mutate(undefined, { onSuccess: () => router.replace("/") })}
        onClose={close}
      >
        <div className="flex flex-col gap-2">
          <label htmlFor={inputId}>
            Type <strong>{CONFIRM_WORD}</strong> to confirm.
          </label>
          <Input
            id={inputId}
            value={typed}
            autoComplete="off"
            onChange={(event) => setTyped(event.target.value)}
          />
        </div>
      </ConfirmDialog>
    </section>
  );
}
