const STEPS = [
  {
    title: "A safety check comes first",
    text: "Every message is checked for signs that you may be in danger. If there are any, the check-in stops and you see helplines. That reply was written in advance. AI does not write it.",
  },
  {
    title: "AI reads your message",
    text: "It notes which of the four areas your words point to: low mood, worry, a distressing event or alcohol.",
  },
  {
    title: "Fixed rules decide what comes next",
    text: "They choose whether to ask another question, start a questionnaire or tell you that Miraat is not the right fit. There are six follow-up questions at most.",
  },
  {
    title: "AI words the follow-up question",
    text: "Each question is checked before you see it. If it fails the check, you get one that was prepared earlier.",
  },
  {
    title: "The questionnaire stays as published",
    text: "Questions and answers are shown word for word. The score is simple addition, with no AI involved.",
  },
  {
    title: "Your result is explained",
    text: "The meaning and next steps are prepared texts. If a short note quotes you, each quote is checked against what you wrote.",
  },
];

export function PipelineSteps() {
  return (
    <ol className="grid gap-x-16 gap-y-10 md:grid-cols-2">
      {STEPS.map(({ title, text }) => (
        <li key={title} className="flex flex-col gap-2">
          <h3 className="text-2xl font-medium">{title}</h3>
          <p className="text-lg text-muted-foreground">{text}</p>
        </li>
      ))}
    </ol>
  );
}
