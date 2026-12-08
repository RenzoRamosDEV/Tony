import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import type { Command, CoreEvent, ResizeEdge, TonyBridge, WindowBridge } from "./bridge/types";

const chatRenders = vi.hoisted(() => ({ count: 0 }));

vi.mock("./components/ChatPanel", async (importOriginal) => {
  const original = await importOriginal<typeof import("./components/ChatPanel")>();
  return {
    ChatPanel: (props: Parameters<typeof original.ChatPanel>[0]) => {
      chatRenders.count += 1;
      return original.ChatPanel(props);
    },
  };
});

const TS = "2026-11-01T10:00:00+00:00";

class FakeWindow implements WindowBridge {
  calls: string[] = [];
  minimize() {
    this.calls.push("minimize");
  }
  toggleMaximize() {
    this.calls.push("toggleMaximize");
  }
  close() {
    this.calls.push("close");
  }
  startMove() {
    this.calls.push("startMove");
  }
  startResize(edge: ResizeEdge) {
    this.calls.push(`startResize:${edge}`);
  }
}

class FakeBridge implements TonyBridge {
  handlers: ((event: CoreEvent) => void)[] = [];
  focusHandlers: (() => void)[] = [];
  sent: Command[] = [];
  window = new FakeWindow();

  onEvent(handler: (event: CoreEvent) => void) {
    this.handlers.push(handler);
  }
  onFocusConfirmation(handler: () => void) {
    this.focusHandlers.push(handler);
  }
  send(command: Command) {
    this.sent.push(command);
  }
  emit(...events: CoreEvent[]) {
    act(() => {
      for (const event of events) {
        this.handlers.forEach((handler) => handler(event));
      }
    });
  }
}

async function mount() {
  const bridge = new FakeBridge();
  render(<App connect={() => Promise.resolve(bridge)} />);
  await act(async () => {
    await Promise.resolve();
  });
  return bridge;
}

const speakToggle = () => screen.getByRole("switch", { name: "Tony me habla" }) as HTMLInputElement;
const level = (value: number) => ({ type: "voice_level", ts: TS, source: "input", level: value }) as unknown as CoreEvent;
const confirmation: CoreEvent = {
  type: "needs_confirmation", ts: TS, task_id: "t1", tool: "filesystem.delete_file",
  args_preview: "{}", question: "¿Borrar?", allow_always: true,
};

const unshownEvents: CoreEvent[] = [
  { type: "mcp_status", ts: TS, agent: "viernes", server: "shell", up: false, reason: "caído" },
  {
    type: "audio_devices", ts: TS, input: [{ name: "Mic A", is_default: true }], output: [],
    selected_input: "Mic A", selected_output: null, input_fallback_warning: null, output_fallback_warning: null,
  } as unknown as CoreEvent,
  level(0.4),
  { type: "task_started", ts: TS, task_id: "t1", agent: "viernes", objetivo: "leer notas" },
  { type: "token_alert", ts: TS, task_id: "t1", total_tokens: 9000, limit: 8000 },
  { type: "future_event", ts: TS } as unknown as CoreEvent,
];

beforeEach(() => {
  chatRenders.count = 0;
});

describe("App", () => {
  it("lays out the title bar, chat, composer, microphone and speech toggle", async () => {
    await mount();

    expect(screen.getByRole("button", { name: "Cerrar" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Chat" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Mensaje" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enviar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Micrófono" })).toBeInTheDocument();
    expect(speakToggle()).toBeInTheDocument();
  });

  it("shows none of the removed elements", async () => {
    await mount();

    expect(document.querySelector(".stage")).toBeNull();
    expect(screen.queryByRole("button", { name: /Actividad|MCPs|Edith|Ajustes/ })).toBeNull();
    expect(screen.queryByRole("combobox", { name: "Modo de respuesta" })).toBeNull();
    expect(screen.queryByRole("radio")).toBeNull();
  });

  it("listens to the bridge once", async () => {
    const bridge = await mount();

    expect(bridge.handlers).toHaveLength(1);
  });

  it("window controls reach the desktop window", async () => {
    const bridge = await mount();

    fireEvent.click(screen.getByRole("button", { name: "Minimizar" }));

    expect(bridge.window.calls).toEqual(["minimize"]);
  });

  it("sends typed messages and shows them", async () => {
    const bridge = await mount();

    fireEvent.change(screen.getByRole("textbox", { name: "Mensaje" }), { target: { value: "Hola" } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));

    expect(bridge.sent).toEqual([{ type: "send_message", text: "Hola" }]);
    expect(screen.getByText("Hola")).toBeInTheDocument();
  });

  it("events drive the chat and the microphone", async () => {
    const bridge = await mount();

    bridge.emit(
      { type: "voice_state", ts: TS, state: "ready", reason: null },
      { type: "token", ts: TS, agent: "jarvis", text: "Buenas tardes" },
    );

    expect(screen.getByRole("button", { name: "Micrófono" })).toBeEnabled();
    expect(screen.getByText("Buenas tardes")).toBeInTheDocument();
  });

  it("reply_mode text turns the toggle off and switching it on sends set_mode both", async () => {
    const bridge = await mount();
    bridge.emit({ type: "reply_mode", ts: TS, mode: "both" });
    expect(speakToggle().checked).toBe(true);

    bridge.emit({ type: "reply_mode", ts: TS, mode: "text" });
    expect(speakToggle().checked).toBe(false);
    fireEvent.click(speakToggle());

    expect(bridge.sent).toEqual([{ type: "set_mode", mode: "both" }]);
  });

  it("events the page does not show add no message and no error", async () => {
    const bridge = await mount();

    bridge.emit(...unshownEvents, { type: "token", ts: TS, agent: "jarvis", text: "Sigo aquí" });

    expect(screen.getAllByRole("listitem").map((item) => item.textContent?.trim())).toEqual(["Jarvis: Sigo aquí"]);
    expect(screen.queryByText(/Error/)).toBeNull();
  });

  it("voice levels do not re-render the chat", async () => {
    const bridge = await mount();
    bridge.emit({ type: "voice_state", ts: TS, state: "listening", reason: null });
    const before = chatRenders.count;

    bridge.emit(level(0.2), level(0.8), level(0.5));

    expect(chatRenders.count).toBe(before);
  });

  it("reply mode and microphone changes do not re-render the chat", async () => {
    const bridge = await mount();
    const before = chatRenders.count;

    bridge.emit(
      { type: "reply_mode", ts: TS, mode: "text" },
      { type: "voice_state", ts: TS, state: "ready", reason: null },
    );

    expect(chatRenders.count).toBe(before);
  });

  it("answering the confirmation sends the command and hides the card", async () => {
    const bridge = await mount();
    bridge.emit(confirmation);
    expect(screen.getByRole("button", { name: "Denegar" })).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "Permitir" }));

    expect(bridge.sent).toEqual([{ type: "confirm", task_id: "t1", decision: "allow" }]);
    expect(screen.queryByRole("button", { name: "Permitir" })).toBeNull();
  });

  it("a focus request puts the focus back on «Denegar»", async () => {
    const bridge = await mount();
    bridge.emit(confirmation);
    screen.getByRole("textbox", { name: "Mensaje" }).focus();

    act(() => bridge.focusHandlers.forEach((handler) => handler()));

    expect(screen.getByRole("button", { name: "Denegar" })).toHaveFocus();
  });

  it("a locked session offers «Introducir PIN», which reopens the PIN prompt", async () => {
    const bridge = await mount();
    bridge.emit({ type: "auth", ts: TS, state: "locked", reason: "cancelled", retry_in_s: 0 } as CoreEvent);

    fireEvent.click(screen.getByRole("button", { name: "Introducir PIN" }));

    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByRole("dialog", { name: /PIN/ })).toBeInTheDocument();
  });

  it("cancelling the PIN prompt sends the cancel and closes it", async () => {
    const bridge = await mount();
    bridge.emit({ type: "auth", ts: TS, state: "locked", reason: "start", retry_in_s: 0 } as CoreEvent);

    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(bridge.sent).toEqual([{ type: "unlock", pin: null }]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows a page error when the bridge is not available", async () => {
    render(<App connect={() => Promise.reject(new Error("no QWebChannel"))} />);
    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByText(/no QWebChannel/)).toBeInTheDocument();
  });

  it("the Google control sends the command and a connected event shows the notice", async () => {
    const bridge = await mount();

    fireEvent.click(screen.getByRole("button", { name: "Conectar con Google" }));
    expect(bridge.sent).toEqual([{ type: "connect_google" }]);

    bridge.emit({ type: "google_auth", ts: TS, state: "pending", reason: null, detail: null, missing_scopes: {} } as CoreEvent);
    expect(screen.getByRole("button", { name: "Conectando con Google…" })).toBeDisabled();

    bridge.emit({ type: "google_auth", ts: TS, state: "connected", reason: null, detail: null, missing_scopes: {} } as CoreEvent);
    expect(screen.getByText("Google conectado")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Conectar con Google" })).toBeEnabled();
  });
});
