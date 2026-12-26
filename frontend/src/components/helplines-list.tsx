"use client";

import { useId, useState } from "react";

import { HelplineCard } from "@/components/helpline-card";
import { InlineError } from "@/components/inline-error";
import { NativeSelect } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { useHelplines, type Helpline } from "@/lib/api/queries";

const REGIONS: { value: Helpline["region"]; label: string }[] = [
  { value: "india", label: "India" },
  { value: "international", label: "Another country" },
];

// The API has no emergency flag, so this entry is found by name.
const EMERGENCY_NAME = "Emergency services";

export function emergencyFirst(helplines: Helpline[]): Helpline[] {
  return [...helplines].sort(
    (a, b) => Number(b.name === EMERGENCY_NAME) - Number(a.name === EMERGENCY_NAME),
  );
}

export function HelplinesList() {
  const regionId = useId();
  const [region, setRegion] = useState<Helpline["region"]>("india");
  const helplines = useHelplines();

  return (
    <div className="flex flex-col gap-6">
      <div className="flex max-w-xs flex-col gap-1">
        <label htmlFor={regionId} className="text-sm font-medium">
          Where are you?
        </label>
        <NativeSelect
          id={regionId}
          value={region}
          onChange={(event) => setRegion(event.target.value as Helpline["region"])}
        >
          {REGIONS.map(({ value, label }) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </NativeSelect>
      </div>

      {helplines.isPending && (
        <div role="status" aria-label="Loading helplines" className="flex flex-col gap-3">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      )}
      {helplines.isError && <InlineError onRetry={() => helplines.refetch()} />}
      {helplines.data && (
        <ul className="flex flex-col gap-4" aria-label="Helplines">
          {emergencyFirst(helplines.data.filter((item) => item.region === region)).map((item) => (
            <li key={item.name}>
              <HelplineCard helpline={item} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
