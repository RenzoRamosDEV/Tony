import { useLayoutEffect, useRef, useState } from "react";

import type { Command } from "../bridge/types";
import type { UiState } from "../state/reducer";
import { Icon } from "./Icon";
import { MicButton } from "./MicButton";
import { SpeakToggle } from "./SpeakToggle";

interface Props {
  autoFocus?: boolean;
  onSend: (text: string) => void;
  voice?: UiState["voice"];
  replyMode?: UiState["replyMode"];
  onCommand?: (command: Command) => void;
}

export function Composer({ onSend, voice, replyMode, onCommand, autoFocus = false }: Props) {
  const [text, setText] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);

  useLayoutEffect(() => {
    const input = field.current;
    if (input) {
      input.style.height = "auto";
      input.style.height = `${input.scrollHeight}px`;
    }
  }, [text]);

  const submit = () => {
    const trimmed = text.trim();
    if (!trimmed) return;
    onSend(trimmed);
    setText("");
    field.current?.focus();
  };

  return (
    <div className="composer">
      <form className="chat-form" onSubmit={(event) => { event.preventDefault(); submit(); }}>
        <button type="button" className="icon-button attachment-button" aria-label="Adjuntar archivo" title="Próximamente" disabled><Icon name="attach" /></button>
        <textarea
          ref={field}
          autoFocus={autoFocus}
          rows={1}
          aria-label="Mensaje"
          placeholder="Escribe un mensaje…"
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
              event.preventDefault();
              submit();
            }
          }}
        />
        {voice && onCommand && <MicButton voice={voice} onCommand={onCommand} />}
        <button type="submit" className="send-button icon-button" aria-label="Enviar" disabled={!text.trim()}><Icon name="send" /></button>
        {replyMode && onCommand && <div className="voice-controls"><SpeakToggle mode={replyMode} onCommand={onCommand} /></div>}
      </form>
      <p className="composer-disclaimer">La IA puede cometer errores. Verifica la información importante.</p>
    </div>
  );
}
