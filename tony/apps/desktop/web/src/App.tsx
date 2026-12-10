import { memo, useCallback, useEffect, useReducer, useRef, useState } from "react";

import { connectBridge } from "./bridge/channel";
import type { Command, CoreEvent, TonyBridge, WindowBridge } from "./bridge/types";
import { ChatPanel } from "./components/ChatPanel";
import { ChatHeader } from "./components/ChatHeader";
import { Composer } from "./components/Composer";
import { PinOverlay } from "./components/PinOverlay";
import { ResizeHandles } from "./components/ResizeHandles";
import { Sidebar } from "./components/Sidebar";
import { TitleBar } from "./components/TitleBar";
import { initialState, reduce } from "./state/reducer";

const Chat = memo(ChatPanel);

interface Props {
  connect?: () => Promise<TonyBridge>;
}

export function App({ connect = connectBridge }: Props) {
  const [state, dispatch] = useReducer(reduce, undefined, initialState);
  const [focusRequest, setFocusRequest] = useState(0);
  const [composerKey, setComposerKey] = useState(0);
  const [windowControls, setWindowControls] = useState<WindowBridge | null>(null);
  const bridge = useRef<TonyBridge | null>(null);

  useEffect(() => {
    let closed = false;
    connect().then(
      (connected) => {
        if (closed) {
          return;
        }
        bridge.current = connected;
        connected.onEvent((event: CoreEvent) => {
          if (closed) return;
          dispatch({ kind: "event", event, now: Date.now() });
          if (event.type === "result" && event.scope === "turn") {
            connected.send({ type: "list_conversations" });
          }
        });
        connected.onFocusConfirmation(() => setFocusRequest((n) => n + 1));
        setWindowControls(connected.window);
        connected.send({ type: "list_conversations" });
      },
      (error: unknown) => {
        const message = error instanceof Error ? error.message : String(error);
        dispatch({ kind: "event", event: { type: "error", ts: "", source: "page", message }, now: Date.now() });
      },
    );
    return () => {
      closed = true;
    };
  }, [connect]);

  const send = useCallback((command: Command) => bridge.current?.send(command), []);
  const sendText = useCallback(
    (text: string) => {
      send({ type: "send_message", text });
      dispatch({ kind: "sent", text });
    },
    [send],
  );
  const answer = useCallback(
    (command: Command) => {
      send(command);
      dispatch({ kind: "confirmation_answered" });
    },
    [send],
  );
  const requestUnlock = useCallback(() => dispatch({ kind: "unlock_requested" }), []);
  const hidePin = useCallback(() => dispatch({ kind: "pin_cancelled" }), []);
  const selectConversation = useCallback((id: string | null) => {
    if (id !== null && id === state.activeConversationId) return;
    dispatch({ kind: "conversation_selected", id });
    send(id === null ? { type: "new_conversation" } : { type: "resume_conversation", id });
    setComposerKey((key) => key + 1);
  }, [send, state.activeConversationId]);

  return (
    <>
      <TitleBar window={windowControls} />
      <ResizeHandles window={windowControls} />
      <div className={`app${windowControls ? " app-frameless" : ""}`}>
        <Sidebar
          conversations={state.conversations}
          activeId={state.activeConversationId}
          account={state.googleAccount}
          google={state.google}
          onCommand={send}
          onSelect={selectConversation}
          navigationDisabled={state.turnInProgress || state.confirmation !== null || state.voice.state === "listening"}
        />
        <main className="chat-main">
          <ChatHeader account={state.googleAccount} model={state.assistantModel} />
          <Chat messages={state.messages} confirmation={state.confirmation} onAnswer={answer} focusRequest={focusRequest} />
          <Composer key={composerKey} autoFocus={composerKey > 0} onSend={sendText} voice={state.voice} replyMode={state.replyMode} onCommand={send} />
        </main>
      </div>
      <PinOverlay pin={state.pin} onCommand={send} onHide={hidePin} onUnlockRequest={requestUnlock} />
    </>
  );
}
