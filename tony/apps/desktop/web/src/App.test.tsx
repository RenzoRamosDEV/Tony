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
    expect(screen.queryByRole("button", { name: /Actividad|MCPs|Edith/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Ajustes" })).toBeDisabled();
    expect(screen.queryByRole("combobox", { name: "Modo de respuesta" })).toBeNull();
    expect(screen.queryByRole("radio")).toBeNull();
  });

  it("listens to the bridge once", async () => {
    const bridge = await mount();

    expect(bridge.handlers).toHaveLength(1);
    expect(bridge.sent).toEqual([{ type: "list_conversations" }]);
  });

  it("resumes the selected conversation and requests new conversations with the exact bridge commands", async () => {
    const bridge = await mount();
    bridge.emit({ type: "conversations", ts: TS, items: [{ id: "a", title: "Plan", last_ts: TS, message_count: 2 }] });
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "Old reply", reply_mode: "text" });
    fireEvent.click(screen.getByRole("button", { name: "Plan" }));
    expect(bridge.sent.at(-1)).toEqual({ type: "resume_conversation", id: "a" });
    expect(screen.getByRole("button", { name: "Plan" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByText("Old reply")).not.toBeInTheDocument();
    expect(screen.getByText("Conversación reanudada")).toBeInTheDocument();
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "Resumed reply", reply_mode: "text" });
    fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
    expect(bridge.sent.at(-1)).toEqual({ type: "new_conversation" });
    expect(screen.getByRole("button", { name: "Plan" })).not.toHaveAttribute("aria-current");
    expect(screen.queryByText("Conversación reanudada")).not.toBeInTheDocument();
    expect(screen.queryByText("Resumed reply")).not.toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Mensaje" })).toHaveFocus();
  });

  it("restores the previously active conversation after a resume error", async () => {
    const bridge = await mount();
    bridge.emit({ type: "conversations", ts: TS, items: [
      { id: "a", title: "Plan", last_ts: TS, message_count: 2 },
      { id: "b", title: "Missing", last_ts: TS, message_count: 2 },
    ] });
    fireEvent.click(screen.getByRole("button", { name: "Plan" }));
    fireEvent.click(screen.getByRole("button", { name: "Missing" }));
    expect(bridge.sent.at(-1)).toEqual({ type: "resume_conversation", id: "b" });
    expect(screen.getByRole("button", { name: "Missing" })).toHaveAttribute("aria-current", "page");
    bridge.emit({ type: "error", ts: TS, source: "resume_conversation", message: "unknown conversation b" });
    expect(screen.getByRole("button", { name: "Plan" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "Missing" })).not.toHaveAttribute("aria-current");
  });

  it("activates the newest saved conversation after the first fresh turn result and list refresh", async () => {
    const bridge = await mount();
    const old = { id: "old", title: "Old", last_ts: TS, message_count: 2 };
    fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
    bridge.emit({ type: "conversations", ts: TS, items: [old] });
    expect(screen.getByRole("button", { name: "Old" })).not.toHaveAttribute("aria-current");
    fireEvent.change(screen.getByRole("textbox", { name: "Mensaje" }), { target: { value: "First turn" } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "First reply", reply_mode: "text" });
    expect(bridge.sent.at(-1)).toEqual({ type: "list_conversations" });
    bridge.emit({ type: "conversations", ts: TS, items: [old,
      { id: "fresh", title: "Fresh", last_ts: "2026-12-09T12:00:00Z", message_count: 2 },
      { id: "middle", title: "Middle", last_ts: "2026-12-08T12:00:00Z", message_count: 2 },
    ] });
    expect(screen.getByRole("button", { name: "Fresh" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("First turn")).toBeInTheDocument();
    expect(screen.getByText("First reply")).toBeInTheDocument();
  });

  it("updates both profile locations from google_account", async () => {
    const bridge = await mount();
    bridge.emit({ type: "google_account", connected: true, name: "Cuenta Prueba", picture: "data:image/png;base64,AA==" });
    expect(screen.getAllByRole("img", { name: "Cuenta Prueba" })).toHaveLength(2);
    expect(screen.getByText("Conectado con Google")).toBeInTheDocument();
  });

  it("refreshes the saved list when a turn ends", async () => {
    const bridge = await mount();
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "Listo", reply_mode: "text" });
    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "list_conversations" }]);
  });

  it("keeps conversation navigation disabled until the current reply finishes", async () => {
    const bridge = await mount();
    bridge.emit({ type: "conversations", ts: TS, items: [{ id: "a", title: "Plan", last_ts: TS, message_count: 2 }] });
    fireEvent.change(screen.getByRole("textbox", { name: "Mensaje" }), { target: { value: "Hola" } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(screen.getByRole("button", { name: "Nueva conversación" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Plan" })).toBeDisabled();
    bridge.emit({ type: "token", ts: TS, agent: "jarvis", text: "Respuesta" });
    fireEvent.click(screen.getByRole("button", { name: "Plan" }));
    expect(bridge.sent.some((command) => command.type === "resume_conversation")).toBe(false);
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "Respuesta", reply_mode: "text" });
    expect(screen.getByRole("button", { name: "Nueva conversación" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Plan" })).toBeEnabled();
    expect(screen.getByText("Respuesta")).toBeInTheDocument();
  });

  it("clears the draft for a new conversation, including when no saved conversation is active", async () => {
    await mount();
    fireEvent.change(screen.getByRole("textbox", { name: "Mensaje" }), { target: { value: "Borrador anterior" } });
    fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
    expect(screen.getByRole("textbox", { name: "Mensaje" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "Mensaje" })).toHaveFocus();
  });

  it("does not clear the visible thread when clicking the already active conversation", async () => {
    const bridge = await mount();
    bridge.emit({ type: "conversations", ts: TS, items: [{ id: "a", title: "Plan", last_ts: TS, message_count: 2 }] });
    fireEvent.click(screen.getByRole("button", { name: "Plan" }));
    bridge.emit({ type: "result", ts: TS, scope: "turn", agent: "jarvis", text: "Respuesta", reply_mode: "text" });
    fireEvent.click(screen.getByRole("button", { name: "Plan" }));
    expect(screen.getByText("Respuesta")).toBeInTheDocument();
    expect(bridge.sent.filter((command) => command.type === "resume_conversation")).toHaveLength(1);
  });

  it("keeps the confirmation card in the message column", async () => {
    const bridge = await mount();
    bridge.emit(confirmation);
    expect(screen.getByRole("region", { name: "Chat" })).toContainElement(screen.getByRole("button", { name: "Denegar" }));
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

    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "send_message", text: "Hola" }]);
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

    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "set_mode", mode: "both" }]);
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

    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "confirm", task_id: "t1", decision: "allow" }]);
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

    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "unlock", pin: null }]);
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
    expect(bridge.sent).toEqual([{ type: "list_conversations" }, { type: "connect_google" }]);

    bridge.emit({ type: "google_auth", ts: TS, state: "pending", reason: null, detail: null, missing_scopes: {} } as CoreEvent);
    expect(screen.getByRole("button", { name: "Conectando con Google…" })).toBeDisabled();

    bridge.emit({ type: "google_auth", ts: TS, state: "connected", reason: null, detail: null, missing_scopes: {} } as CoreEvent);
    expect(screen.getByText("Google conectado")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Conectar con Google" })).toBeEnabled();
  });
});
