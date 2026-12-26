import type { Metadata } from "next";

import { Questionnaire } from "@/components/questionnaire/questionnaire";

export const metadata: Metadata = { title: "Questionnaire | Miraat" };

export default function QuestionnairePage() {
  return <Questionnaire />;
}
