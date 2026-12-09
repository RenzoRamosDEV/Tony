import { useEffect, useRef } from "react";

import type { Command, NeedsConfirmationEvent } from "../bridge/types";
import { renderMarkdown } from "../markdown";
import type { ChatMessage } from "../state/reducer";
import { ConfirmationCard } from "./ConfirmationCard";
import { Icon } from "./Icon";

interface Props {
  messages: ChatMessage[];
  confirmation?: NeedsConfirmationEvent | null;
  onAnswer?: (command: Command) => void;
  focusRequest?: number;
}

function MessageText({ message }: { message: ChatMessage }) {
  if (message.kind !== "agent") {
    return <span className="chat-text">{message.text}</span>;
  }
  return <div className="chat-text markdown" dangerouslySetInnerHTML={{ __html: renderMarkdown(message.text) }} />;
}

export function ChatPanel({ messages, confirmation, onAnswer, focusRequest = 0 }: Props) {
  const listRef = useRef<HTMLUListElement>(null);

  useEffect(() => {
    const list = listRef.current;
    if (list) {
      list.scrollTop = list.scrollHeight;
    }
  }, [messages, confirmation, focusRequest]);

  return (
    <section className="chat" aria-label="Chat">
      <ul className="chat-lines" ref={listRef} aria-label="Mensajes">
        {messages.length === 0 && !confirmation ? (
          <li className="chat-empty">La conversación aparece aquí, hablada o escrita.</li>
        ) : (
          messages.map((message) =>
            message.kind === "notice" ? (
              <li key={message.id} className="chat-line chat-line-notice" role="status">
                <MessageText message={message} />
              </li>
            ) : (
              <li key={message.id} className={`chat-line chat-line-${message.kind}`}>
                {message.kind === "agent" && <span className="ai-avatar" aria-hidden="true"><Icon name="sparkle" /></span>}
                <div className="chat-bubble">
                  <span className="chat-speaker sr-only">{message.label}:</span>{" "}
                  <MessageText message={message} />
                </div>
              </li>
            ),
          )
        )}
        {confirmation && onAnswer && (
          <li className="chat-confirmation">
            <ConfirmationCard confirmation={confirmation} onAnswer={onAnswer} focusRequest={focusRequest} />
          </li>
        )}
      </ul>
    </section>
  );
}
