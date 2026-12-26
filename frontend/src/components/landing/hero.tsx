"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef } from "react";

import { Water } from "@/components/landing/water";
import { StartCheckIn } from "@/components/start-check-in";
import lake from "../../../public/images/mirror-lake.webp";

const SHORE = 0.472;

export function Hero() {
  const photoRef = useRef<HTMLImageElement>(null);

  return (
    // The photo is sized from the hero's height so the shoreline always sits 72% down.
    <section className="relative h-(--hero) overflow-hidden bg-sky text-ink [--hero:max(100svh-4.5rem,40rem)] [--photo:max(100vw,1.25*var(--hero))]">
      <div className="absolute top-[calc(0.72*var(--hero)-0.353*var(--photo))] left-1/2 aspect-[4/3] w-(--photo) -translate-x-1/2">
        <Image
          ref={photoRef}
          src={lake}
          alt="A still lake at dusk. Autumn trees and a blue mountain are mirrored in the water."
          fill
          preload
          sizes="(max-width: 640px) 200vw, 100vw"
          className="mask-[linear-gradient(transparent,black_10%)]"
        />
        <Water photoRef={photoRef} shore={SHORE} />
      </div>

      <div className="relative mx-auto flex max-w-6xl flex-col items-center gap-5 px-4 pt-6 text-center sm:pt-[max(1.5rem,6svh)]">
        <h1 className="text-5xl font-normal sm:text-6xl lg:text-7xl">Check in with how you feel</h1>
        <p className="max-w-xl text-lg text-pretty sm:text-xl">
          Say what has been going on, in your own words. Miraat finds the right questionnaire for
          you and explains your score.
        </p>
        <div className="flex flex-col items-center gap-x-6 gap-y-2 sm:flex-row">
          <StartCheckIn className="bg-ink text-sky hover:bg-ink/85" />
          <Link
            href="#how-it-works"
            className="inline-flex min-h-10 items-center underline underline-offset-4"
          >
            See how it works
          </Link>
        </div>
      </div>
    </section>
  );
}
