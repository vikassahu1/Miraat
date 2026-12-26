import { Info } from "lucide-react";
import type { ReactNode } from "react";

export function Callout({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-3 rounded-xl bg-dawn p-5">
      <Info aria-hidden className="mt-1 size-4 shrink-0 text-primary" />
      <div>{children}</div>
    </div>
  );
}
