"use client";

import { cn } from "cn";
import { useEffect, useId, useRef, useState } from "react";

const MAX_SCORE = 27;
// The published PHQ-9 ranges, as in backend/app/instruments/data/phq9.yaml.
const BANDS = [
  { label: "minimal", min: 0, max: 4 },
  { label: "mild", min: 5, max: 9 },
  { label: "moderate", min: 10, max: 14 },
  { label: "moderately severe", min: 15, max: 19 },
  { label: "severe", min: 20, max: MAX_SCORE },
];

export function ScoreExplorer() {
  const sliderId = useId();
  const sliderRef = useRef<HTMLInputElement>(null);
  const [score, setScore] = useState(8);
  const band = BANDS.findLast(({ min }) => score >= min) ?? BANDS[0];

  // The slider can be moved before the page's code has loaded.
  useEffect(() => {
    if (sliderRef.current) {
      setScore(Number(sliderRef.current.value));
    }
  }, []);

  return (
    <div className="flex flex-col gap-8">
      <p aria-live="polite" className="text-3xl sm:text-5xl">
        A score of {score} is in the{" "}
        <strong className="font-semibold text-maple">{band.label}</strong> range.
      </p>
      <div className="flex flex-col gap-3">
        <label htmlFor={sliderId} className="text-lg">
          Move the slider to try a PHQ-9 score
        </label>
        <input
          ref={sliderRef}
          id={sliderId}
          type="range"
          min={0}
          max={MAX_SCORE}
          value={score}
          aria-valuetext={`${score}, ${band.label}`}
          onChange={(event) => setScore(Number(event.target.value))}
          className="h-10 w-full cursor-pointer rounded-full accent-primary outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        />
        <ol aria-hidden className="flex gap-1">
          {BANDS.map(({ label, min, max }) => (
            <li key={label} style={{ flexGrow: max - min + 1 }} className="basis-0">
              <span
                className={cn(
                  "block h-2 rounded-full transition-colors",
                  label === band.label ? "bg-maple" : "bg-border",
                )}
              />
              <span className="mt-2 block text-sm">
                {min} to {max}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
