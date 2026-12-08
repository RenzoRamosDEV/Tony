import { memo, useCallback, useEffect, useReducer, useRef, useState } from "react";

import { connectBridge } from "./bridge/channel";
import type { Command, CoreEvent, TonyBridge, WindowBridge } from "./bridge/types";
import { ChatPanel } from "./components/ChatPanel";
import { ConfirmationCard } from "./components/ConfirmationCard";
import { MicButton } from "./components/MicButton";
import { PinOverlay } from "./components/PinOverlay";
import { ResizeHandles } from "./components/ResizeHandles";
import { SpeakToggle } from "./components/SpeakToggle";
import { TitleBar } from "./components/TitleBar";
import { initialState, reduce } from "./state/reducer";

const Chat = memo(ChatPanel);

interface Props {
  connect?: () => Promise<TonyBridge>;
}

export function App({ connect = connectBridge }: Props) {
  const [state, dispatch] = useReducer(reduce, undefined, initialState);
  const [focusRequest, setFocusRequest] = useState(0);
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
        connected.onEvent((event: CoreEvent) => dispatch({ kind: "event", event, now: Date.now() }));
        connected.onFocusConfirmation(() => setFocusRequest((n) => n + 1));
        setWindowControls(connected.window);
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

  return (
    <>
      <TitleBar window={windowControls} google={state.google} onCommand={send} />
      <ResizeHandles window={windowControls} />
      <main className="app">
        <Chat messages={state.messages} onSend={sendText} />
        <div className="voice-controls">
          <MicButton voice={state.voice} onCommand={send} />
          <SpeakToggle mode={state.replyMode} onCommand={send} />
        </div>
      </main>
      {state.confirmation ? (
        <ConfirmationCard confirmation={state.confirmation} onAnswer={answer} focusRequest={focusRequest} />
      ) : null}
      <PinOverlay pin={state.pin} onCommand={send} onHide={hidePin} onUnlockRequest={requestUnlock} />
    </>
  );
}
