import Image from "next/image";
import type { ReactNode } from "react";

import lilacLake from "../../public/images/lilac-lake.webp";

/** Content with the calm lake photo next to it on wide screens. */
export function BesideLake({ children }: { children: ReactNode }) {
  return (
    <div className="grid gap-16 lg:grid-cols-[1.35fr_1fr]">
      <div>{children}</div>
      <div className="relative hidden h-[34rem] overflow-hidden rounded-2xl lg:sticky lg:top-28 lg:block">
        <Image src={lilacLake} alt="" fill sizes="30rem" className="object-cover object-[75%_50%]" />
      </div>
    </div>
  );
}
