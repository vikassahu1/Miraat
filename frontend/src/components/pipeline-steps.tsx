type Step = {
  title: string;
  by: "Code" | "Language model";
  text: string;
};

const STEPS: Step[] = [
  {
    title: "Safety check",
    by: "Code",
    text: "Rules and a language model look for signs of crisis in what you write. If they find any, screening stops and Miraat shows helplines. The crisis reply is fixed text written in advance.",
  },
  {
    title: "Reading your message",
    by: "Language model",
    text: "A language model notes which of low mood, anxiety, trauma or alcohol use your words point to. It returns structured evidence, not a diagnosis.",
  },
  {
    title: "Deciding what to do next",
    by: "Code",
    text: "Plain code adds up the evidence. It decides whether to ask another question, start a questionnaire, or say Miraat cannot help. It asks six follow-up questions at most.",
  },
  {
    title: "Asking the next question",
    by: "Language model",
    text: "A language model words each follow-up question. Code checks it, and swaps in a prepared question if it fails.",
  },
  {
    title: "Running the questionnaire",
    by: "Code",
    text: "Questions and answer options come word for word from the published questionnaire. Code adds up the score and finds the band.",
  },
  {
    title: "Showing the result",
    by: "Code",
    text: "The score, what it means and next steps come from templates. A short note quoting your own words may be added, and every quote in it is checked against what you wrote.",
  },
];

export function PipelineSteps() {
  return (
    <ol className="flex flex-col gap-5">
      {STEPS.map(({ title, by, text }) => (
        <li key={title} className="flex flex-col gap-1">
          <h3 className="text-lg font-semibold">{title}</h3>
          <p className="text-sm text-muted-foreground">Done by: {by.toLowerCase()}</p>
          <p className="max-w-prose">{text}</p>
        </li>
      ))}
    </ol>
  );
}
