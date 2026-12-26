import { cn } from "cn";

export type Message = { role: string; content: string };

export function MessageList({ messages }: { messages: Message[] }) {
  return (
    <div role="log" aria-label="Conversation">
      <ul className="flex flex-col gap-3">
        {messages.map(({ role, content }, index) => (
          <li
            key={index}
            className={cn(
              "max-w-[85%] rounded-lg px-4 py-3 whitespace-pre-wrap break-words",
              role === "user"
                ? "self-end bg-primary text-primary-foreground"
                : "self-start border bg-card",
            )}
          >
            <span className="sr-only">{role === "user" ? "You: " : "Miraat: "}</span>
            {content}
          </li>
        ))}
      </ul>
    </div>
  );
}
