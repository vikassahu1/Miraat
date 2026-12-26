"use client";

import type { ReactNode } from "react";
import { toast } from "sonner";

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

const COLORS = [
  { name: "background", className: "bg-background" },
  { name: "card", className: "bg-card" },
  { name: "muted", className: "bg-muted" },
  { name: "primary", className: "bg-primary" },
  { name: "destructive", className: "bg-destructive" },
];

const BANDS = [
  { label: "Minimal", className: "bg-band-low" },
  { label: "Moderate", className: "bg-band-mid" },
  { label: "Severe", className: "bg-band-high" },
];

const TYPE_SCALE = [
  "text-xs",
  "text-sm",
  "text-base",
  "text-lg",
  "text-xl",
  "text-2xl",
  "text-3xl",
  "text-4xl",
];

const RADII = ["rounded-sm", "rounded-lg", "rounded-xl"];

const FREQUENCIES = ["Not at all", "Several days", "Nearly every day"];

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 border-t pt-6">
      <h2 className="text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function Gallery() {
  return (
    <div className="flex flex-col gap-10">
      <h1 className="text-3xl font-semibold">Design</h1>

      <Section title="Colour">
        <ul className="flex flex-wrap gap-4">
          {COLORS.map(({ name, className }) => (
            <li key={name} className="flex flex-col gap-1 text-sm">
              <span className={`size-16 rounded-lg border ${className}`} />
              {name}
            </li>
          ))}
        </ul>
        <ul className="flex flex-wrap gap-2">
          {BANDS.map(({ label, className }) => (
            <li key={label} className={`rounded-sm px-3 py-1 text-sm ${className}`}>
              {label}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Type and radius">
        <ul className="flex flex-col gap-1">
          {TYPE_SCALE.map((size) => (
            <li key={size} className={size}>
              {size}: How have you been feeling?
            </li>
          ))}
        </ul>
        <ul className="flex gap-4">
          {RADII.map((radius) => (
            <li key={radius} className={`border bg-card px-4 py-3 text-sm ${radius}`}>
              {radius}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Buttons">
        <div className="flex flex-wrap items-center gap-3">
          <Button>Continue</Button>
          <Button variant="outline">Back</Button>
          <Button variant="secondary">Skip</Button>
          <Button variant="ghost">Cancel</Button>
          <Button variant="destructive">Delete result</Button>
          <Button variant="link">Learn more</Button>
          <Button disabled>Continue</Button>
        </div>
      </Section>

      <Section title="Fields">
        <label className="flex max-w-sm flex-col gap-1 text-sm">
          Email
          <Input type="email" autoComplete="email" />
        </label>
        <label className="flex flex-col gap-1 text-sm">
          What has been on your mind?
          <Textarea />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <Checkbox />I understand this is not a diagnosis
        </label>
        <RadioGroup aria-label="How often">
          {FREQUENCIES.map((frequency) => (
            <label key={frequency} className="flex items-center gap-2 text-sm">
              <RadioGroupItem value={frequency} />
              {frequency}
            </label>
          ))}
        </RadioGroup>
      </Section>

      <Section title="Overlays">
        <div className="flex flex-wrap gap-3">
          <Dialog>
            <DialogTrigger asChild>
              <Button variant="outline">Open dialog</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Start again?</DialogTitle>
                <DialogDescription>Your answers so far will be cleared.</DialogDescription>
              </DialogHeader>
            </DialogContent>
          </Dialog>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="outline">Show tooltip</Button>
            </TooltipTrigger>
            <TooltipContent>Extra detail about a control</TooltipContent>
          </Tooltip>
          <Button variant="outline" onClick={() => toast.success("Answer saved")}>
            Show toast
          </Button>
        </div>
        <Accordion type="single" collapsible>
          <AccordionItem value="why">
            <AccordionTrigger>Why this question?</AccordionTrigger>
            <AccordionContent>It helps choose the right questionnaire.</AccordionContent>
          </AccordionItem>
        </Accordion>
      </Section>

      <Section title="Loading">
        <div role="status" aria-label="Loading" className="flex flex-col gap-2">
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      </Section>
    </div>
  );
}
