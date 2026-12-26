import { ExternalLink, Phone } from "lucide-react";

import type { Helpline } from "@/lib/api/queries";

function dialLink(number: string): string {
  return `tel:${number.replace(/[^\d+]/g, "")}`;
}

function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" }).format(
    new Date(isoDate),
  );
}

export function HelplineCard({ helpline }: { helpline: Helpline }) {
  const { name, description, number, alternative_number, website, source_url, verified_on } =
    helpline;

  return (
    <article className="flex flex-col gap-3 rounded-lg border bg-card p-4">
      <div>
        <h2 className="text-lg font-semibold">{name}</h2>
        <p className="text-muted-foreground">{description}</p>
      </div>
      <ul className="flex flex-col gap-2">
        {number && (
          <li>
            <a
              href={dialLink(number)}
              className="inline-flex min-h-10 items-center gap-2 text-2xl font-semibold text-primary underline-offset-4 hover:underline"
            >
              <Phone aria-hidden className="size-5" />
              <span className="sr-only">Call {name}: </span>
              {number}
            </a>
          </li>
        )}
        {alternative_number && (
          <li>
            <a
              href={dialLink(alternative_number)}
              className="inline-flex min-h-10 items-center text-primary underline underline-offset-4"
            >
              <span className="sr-only">Other number for {name}: </span>
              {alternative_number}
            </a>
          </li>
        )}
        {website && (
          <li>
            <a
              href={website}
              rel="noreferrer"
              className="inline-flex min-h-10 items-center gap-2 text-primary underline underline-offset-4"
            >
              <ExternalLink aria-hidden className="size-4" />
              Visit the website
            </a>
          </li>
        )}
      </ul>
      <p className="text-sm text-muted-foreground">
        Checked on {formatDate(verified_on)}.{" "}
        <a href={source_url} rel="noreferrer" className="underline underline-offset-4">
          Source
        </a>
      </p>
    </article>
  );
}
