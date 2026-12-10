import { describe, expect, it } from "vitest";

import type { CoreEvent, ToolCallEvent } from "../bridge/types";
import { initialState, micView, reduce, type UiAction, type UiState } from "./reducer";

const TS = "2026-11-01T10:00:00+00:00";
const NOW = 1_000_000;

describe("Google account profile", () => {
  it("starts disconnected without invented profile data", () => {
    expect(initialState().googleAccount).toEqual({ connected: false, name: null, picture: null });
  });

  it("accepts google_account without a timestamp and leaves streaming and auth notices intact", () => {
    const state = apply(
      token("jarvis", "Ho"),
      { type: "google_account", connected: true, name: "Cuenta de prueba", picture: "data:image/png;base64,AA==" },
      google("connected"),
      token("jarvis", "la"),
    );
    expect(state.googleAccount).toEqual({ connected: true, name: "Cuenta de prueba", picture: "data:image/png;base64,AA==" });
    expect(state.messages.filter((m) => m.kind === "agent").map((m) => m.text)).toEqual(["Hola"]);
    expect(notices(state)).toEqual(["Google conectado"]);
  });

  it("replaces stale profile fields, including null values and disconnects", () => {
    const state = apply(
      { type: "google_account", connected: true, name: "Cuenta de prueba", picture: "data:image/png;base64,AA==" },
      { type: "google_account", connected: false, name: null, picture: null },
    );
    expect(state.googleAccount).toEqual({ connected: false, name: null, picture: null });
  });
});

function apply(...items: (CoreEvent | UiAction)[]): UiState {
  return items.reduce<UiState>(
    (state, item) => reduce(state, "kind" in item ? item : { kind: "event", event: item, now: NOW }),
    initialState(),
  );
}

const token = (agent: string, text: string): CoreEvent => ({ type: "token", ts: TS, agent, text });
const turnStarted = (writes: boolean): CoreEvent => ({
  type: "turn_started", ts: TS, agent: "jarvis", origin: "text", reply_mode: "auto", speaks: !writes, writes,
});
const turnResult = (text: string): CoreEvent => ({
  type: "result", ts: TS, scope: "turn", agent: "jarvis", text, reply_mode: "auto",
});
const toolCall = (taskId = "t1", over: Partial<ToolCallEvent> = {}): ToolCallEvent => ({
  type: "tool_call", ts: TS, task_id: taskId, agent: "viernes", tool: "filesystem.read_file",
  args_preview: "{}", verdict: "allow", rule: "r/allow", user_decision: null, ...over,
});
const taskResult = (taskId = "t1"): CoreEvent => ({
  type: "result", ts: TS, scope: "task", task_id: taskId, agent: "viernes", outcome: "ok",
  result: { resumen: "hecho" }, input_tokens: 100, output_tokens: 20, elapsed_ms: 1500,
});
const confirmation = (taskId = "t1", allowAlways = true): CoreEvent => ({
  type: "needs_confirmation", ts: TS, task_id: taskId, tool: "filesystem.delete_file",
  args_preview: '{"path": "a.md"}', question: "¿Borrar a.md?", allow_always: allowAlways,
});
const auth = (state: "locked" | "unlocked", reason: string, retry = 0): CoreEvent =>
  ({ type: "auth", ts: TS, state, reason, retry_in_s: retry }) as CoreEvent;
const voice = (state: string, reason: string | null = null): CoreEvent =>
  ({ type: "voice_state", ts: TS, state, reason }) as CoreEvent;
const error = (source: string, message = "fallo"): CoreEvent => ({ type: "error", ts: TS, source, message });

describe("conversation navigation", () => {
  const summaries: CoreEvent = {
    type: "conversations", ts: TS,
    items: [
      { id: "old", title: "Old", last_ts: "2026-11-01T10:00:00Z", message_count: 2 },
      { id: "new", title: "New", last_ts: "2026-11-01T11:00:00Z", message_count: 2 },
      { id: "middle", title: "Middle", last_ts: "2026-11-01T10:30:00Z", message_count: 2 },
    ],
  };

  it("clears the old thread and adds a resume notice without disrupting later streaming", () => {
    const state = apply(
      { kind: "sent", text: "Old message" }, turnResult("Old reply"),
      { kind: "conversation_selected", id: "old" },
      token("jarvis", "Ho"), google("connected"), token("jarvis", "la"), turnResult("Hola"),
    );
    expect(state.activeConversationId).toBe("old");
    expect(notices(state)).toEqual(["Conversación reanudada", "Google conectado"]);
    expect(state.messages.filter((message) => message.kind !== "notice")).toEqual([
      expect.objectContaining({ kind: "agent", text: "Hola", open: false }),
    ]);
  });

  it.each([null, "old"])("restores the previous active id %s when resume fails", (previousId) => {
    const before = { ...initialState(), activeConversationId: previousId };
    const selected = reduce(before, { kind: "conversation_selected", id: "missing" });
    const failed = reduce(selected, { kind: "event", event: error("resume_conversation"), now: NOW });
    expect(failed.activeConversationId).toBe(previousId);
    expect(failed.messages.at(-1)?.text).toBe("Error (resume_conversation): fallo");
  });

  it("does not roll back selection for unrelated errors or a later new conversation", () => {
    expect(apply(
      { kind: "conversation_selected", id: "old" }, error("listen"),
    ).activeConversationId).toBe("old");
    expect(apply(
      { kind: "conversation_selected", id: "old" },
      { kind: "conversation_selected", id: null }, error("resume_conversation"),
    ).activeConversationId).toBeNull();
  });

  it("waits for the first turn result then selects the highest last_ts only once", () => {
    let state = apply({ kind: "conversation_selected", id: null }, summaries, taskResult(), summaries);
    expect(state.activeConversationId).toBeNull();
    state = reduce(state, { kind: "event", event: turnResult("First reply"), now: NOW });
    expect(state.activeConversationId).toBeNull();
    const refreshed = reduce(state, { kind: "event", event: summaries, now: NOW });
    expect(refreshed.activeConversationId).toBe("new");
    expect(refreshed.messages).toBe(state.messages);
    expect(reduce(refreshed, { kind: "event", now: NOW, event: {
      type: "conversations", ts: TS, items: [{ id: "other", title: "Other", last_ts: "2026-12-01", message_count: 2 }],
    } }).activeConversationId).toBe("new");
  });

  it("does not infer selection from initial history or override an explicitly resumed conversation", () => {
    expect(apply(summaries).activeConversationId).toBeNull();
    expect(apply(
      { kind: "conversation_selected", id: null }, turnResult("First reply"),
      { kind: "conversation_selected", id: "old" }, summaries,
    ).activeConversationId).toBe("old");
  });

  it("keeps the first conversation when the newest timestamps tie", () => {
    const state = apply(
      { kind: "conversation_selected", id: null }, turnResult("First reply"),
      { type: "conversations", ts: TS, items: [
        { id: "first", title: "First", last_ts: TS, message_count: 2 },
        { id: "second", title: "Second", last_ts: TS, message_count: 2 },
      ] },
    );
    expect(state.activeConversationId).toBe("first");
  });

  it("waits through empty refreshes until the first saved conversation appears", () => {
    const empty = apply(
      { kind: "conversation_selected", id: null }, turnResult("First reply"),
      { type: "conversations", ts: TS, items: [] },
    );
    expect(empty.activeConversationId).toBeNull();
    expect(empty.freshConversation).toBe("awaiting_list");
    const saved = reduce(empty, { kind: "event", event: summaries, now: NOW });
    expect(saved.activeConversationId).toBe("new");
    expect(saved.freshConversation).toBeNull();
  });

  it.each([null, "saved"])("releases the previous turn when selecting %s", (id) => {
    const before = apply(turnStarted(false));
    const selected = reduce(before, { kind: "conversation_selected", id });
    expect(selected.turnInProgress).toBe(false);
    expect(selected.writes).toBe(true);
  });
});

describe("chat", () => {
  it("tracks pending text and voice turns and releases navigation on completion or failure", () => {
    expect(initialState().turnInProgress).toBe(false);
    expect(apply({ kind: "sent", text: "Hola" }).turnInProgress).toBe(true);
    expect(apply(turnStarted(false)).turnInProgress).toBe(true);
    expect(apply({ type: "transcript", ts: TS, text: "Hola" }).turnInProgress).toBe(true);
    expect(apply(token("jarvis", "Hola")).turnInProgress).toBe(true);
    expect(apply(turnStarted(true), turnResult("Hola")).turnInProgress).toBe(false);
    expect(apply(turnStarted(true), error("front")).turnInProgress).toBe(false);
    expect(apply({ kind: "sent", text: "Hola" }, error("send_message")).turnInProgress).toBe(false);
  });

  it("streams tokens into one bubble per agent with its label and colour", () => {
    const state = apply(token("jarvis", "Hola"), token("jarvis", ", señor"), token("viernes", "Leo"));

    expect(state.messages.map((m) => [m.label, m.colour, m.text])).toEqual([
      ["Jarvis", "#2F6FED", "Hola, señor"],
      ["Viernes", "#2E9E5B", "Leo"],
    ]);
  });

  it("uses Edith's colour and a neutral colour for unknown agents", () => {
    const state = apply(token("edith", "x"), token("otro", "y"));

    expect(state.messages.map((m) => m.colour)).toEqual(["#E0A100", "#6B7280"]);
  });

  it("starts a new bubble after the turn result closes the streamed one", () => {
    const state = apply(token("jarvis", "Uno"), turnResult("Uno"), token("jarvis", "Dos"));

    expect(state.messages.map((m) => m.text)).toEqual(["Uno", "Dos"]);
  });

  it("a non-writing turn hides its tokens and adds the full result", () => {
    const state = apply(turnStarted(false), token("jarvis", "Ho"), token("jarvis", "la"), turnResult("Hola."));

    expect(state.messages.map((m) => [m.agent, m.text])).toEqual([["jarvis", "Hola."]]);
  });

  it("a writing turn shows its tokens and does not repeat the result", () => {
    const state = apply(turnStarted(true), token("jarvis", "Hola."), turnResult("Hola."));

    expect(state.messages.map((m) => m.text)).toEqual(["Hola."]);
  });

  it("an empty result of a non-writing turn adds nothing", () => {
    expect(apply(turnStarted(false), turnResult("")).messages).toEqual([]);
  });

  it("the next turn writes again after a non-writing one ended", () => {
    const state = apply(turnStarted(false), turnResult("A."), token("jarvis", "B"));

    expect(state.messages.map((m) => m.text)).toEqual(["A.", "B"]);
  });

  it("a transcript is a user bubble labelled «Tú (voz)»", () => {
    const [message] = apply({ type: "transcript", ts: TS, text: "¿Qué hora es?" }).messages;

    expect([message?.kind, message?.label, message?.text]).toEqual(["user", "Tú (voz)", "¿Qué hora es?"]);
  });

  it("a sent message is a user bubble labelled «Tú»", () => {
    const [message] = apply({ kind: "sent", text: "Hola" }).messages;

    expect([message?.kind, message?.label, message?.text]).toEqual(["user", "Tú", "Hola"]);
  });

  it("progress is a bubble of its agent", () => {
    const [message] = apply({ type: "progress", ts: TS, agent: "jarvis", text: "Un momento." }).messages;

    expect([message?.agent, message?.text]).toEqual(["jarvis", "Un momento."]);
  });

  it("an error is a system line naming its source", () => {
    const [message] = apply(error("listen", "sin micrófono")).messages;

    expect([message?.kind, message?.text]).toEqual(["system", "Error (listen): sin micrófono"]);
  });

  it("a front error lets the next tokens be written", () => {
    const state = apply(turnStarted(false), error("front"), token("jarvis", "x"));

    expect(state.messages.map((m) => m.text)).toEqual(["Error (front): fallo", "x"]);
  });

  it("messages get unique ids", () => {
    const ids = apply({ kind: "sent", text: "a" }, { kind: "sent", text: "b" }).messages.map((m) => m.id);

    expect(new Set(ids).size).toBe(2);
  });
});

describe("reply mode", () => {
  it("starts at auto and follows reply_mode", () => {
    expect(initialState().replyMode).toBe("auto");
    expect(apply({ type: "reply_mode", ts: TS, mode: "both" }).replyMode).toBe("both");
  });
});

describe("microphone", () => {
  it.each([
    ["loading", null, false, "Micrófono", "Cargando los modelos de voz…"],
    ["ready", null, true, "Micrófono", "Pulse para decir una frase"],
    ["listening", null, true, "Escuchando…", "Escuchando: pulse para parar"],
    ["unavailable", "sin extra voice", false, "Micrófono", "Voz no disponible: sin extra voice"],
  ])("%s", (name, reason, enabled, label, tooltip) => {
    expect(micView(apply(voice(name, reason)).voice)).toEqual({ enabled, label, tooltip });
  });

  it("starts loading", () => {
    expect(initialState().voice).toEqual({ state: "loading", reason: null });
  });
});

describe("confirmation", () => {
  it("is set by needs_confirmation", () => {
    expect(apply(confirmation()).confirmation?.task_id).toBe("t1");
  });

  it.each([
    ["tool_call", toolCall("t1")],
    ["task result", taskResult("t1")],
  ])("is cleared by a %s of its task", (_name, event) => {
    expect(apply(confirmation(), event).confirmation).toBeNull();
  });

  it("is kept by events of another task", () => {
    expect(apply(confirmation(), toolCall("t2"), taskResult("t2")).confirmation?.task_id).toBe("t1");
  });

  it("is cleared when answered locally", () => {
    expect(apply(confirmation(), { kind: "confirmation_answered" }).confirmation).toBeNull();
  });
});

describe("PIN view", () => {
  it("explains that a rejected PIN was incorrect", () => {
    expect(apply(auth("locked", "wrong_pin")).pin.message).toBe("PIN incorrecto.");
  });

  it.each(["start", "idle", "wrong_pin", "backoff"])("prompts for %s", (reason) => {
    expect(apply(auth("locked", reason)).pin.mode).toBe("prompt");
  });

  it.each(["unlocked", "not_required", "cancelled"])("hides for %s", (reason) => {
    expect(apply(auth("locked", "start"), auth("locked", reason)).pin.mode).toBe("hidden");
  });

  it("explains no_lock_file with tony pin set", () => {
    const pin = apply(auth("locked", "no_lock_file")).pin;

    expect(pin.mode).toBe("explain");
    expect(pin.message).toContain("tony pin set");
  });

  it("keeps the back-off deadline from retry_in_s", () => {
    expect(apply(auth("locked", "wrong_pin", 10)).pin.retryAt).toBe(NOW + 10_000);
  });

  it("can unlock only while locked", () => {
    expect(apply(auth("locked", "cancelled")).pin.canUnlock).toBe(true);
    expect(apply(auth("unlocked", "unlocked"), auth("locked", "cancelled")).pin.canUnlock).toBe(true);
    expect(apply(auth("unlocked", "unlocked")).pin.canUnlock).toBe(false);
  });

  it("an unlock request reopens the prompt while locked", () => {
    const pin = apply(auth("locked", "cancelled"), { kind: "unlock_requested" }).pin;

    expect([pin.mode, pin.message]).toEqual(["prompt", "Introduzca el PIN de Edith para permitir tareas delegadas."]);
  });

  it("an unlock request does nothing while unlocked", () => {
    expect(apply(auth("unlocked", "unlocked"), { kind: "unlock_requested" }).pin.mode).toBe("hidden");
  });

  it("cancelling hides the prompt", () => {
    expect(apply(auth("locked", "start"), { kind: "pin_cancelled" }).pin.mode).toBe("hidden");
  });
});

describe("speak-only turn", () => {
  it("still writes the full reply once", () => {
    const state = apply(
      { type: "reply_mode", ts: TS, mode: "both" },
      turnStarted(false),
      token("jarvis", "Buenas "),
      token("jarvis", "tardes, señor."),
      turnResult("Buenas tardes, señor."),
    );

    expect(state.messages.map((m) => [m.label, m.text])).toEqual([["Jarvis", "Buenas tardes, señor."]]);
  });
});

describe("state shape", () => {
  it("holds the chat view and pending conversation navigation", () => {
    expect(Object.keys(initialState()).sort()).toEqual(
      ["activeConversationId", "assistantModel", "confirmation", "conversations", "freshConversation", "google", "googleAccount", "messages", "nextId", "pendingResume", "pin", "replyMode", "turnInProgress", "voice", "writes"],
    );
  });
});

describe("events the page does not show", () => {
  const ignored: [string, CoreEvent][] = [
    ["mcp_status", { type: "mcp_status", ts: TS, agent: "viernes", server: "shell", up: false, reason: "caído" }],
    ["audio_devices", {
      type: "audio_devices", ts: TS, input: [{ name: "Mic A", is_default: true }], output: [],
      selected_input: "Mic A", selected_output: null, input_fallback_warning: null, output_fallback_warning: null,
    } as unknown as CoreEvent],
    ["voice_level", { type: "voice_level", ts: TS, source: "input", level: 1 } as unknown as CoreEvent],
    ["task_started", { type: "task_started", ts: TS, task_id: "t1", agent: "viernes", objetivo: "leer notas" }],
    ["token_alert", { type: "token_alert", ts: TS, task_id: "t1", total_tokens: 9000, limit: 8000 }],
    ["future_event", { type: "future_event", ts: TS } as unknown as CoreEvent],
  ];

  it.each(ignored)("%s leaves the state unchanged", (_name, event) => {
    const before = apply({ kind: "sent", text: "Hola" }, confirmation());

    expect(reduce(before, { kind: "event", event, now: NOW })).toEqual(before);
  });

  it.each(ignored)("%s keeps the same state object so the chat does not re-render", (_name, event) => {
    const before = apply({ kind: "sent", text: "Hola" });

    expect(reduce(before, { kind: "event", event, now: NOW })).toBe(before);
  });
});

const GMAIL = [
  "https://www.googleapis.com/auth/gmail.modify",
  "https://www.googleapis.com/auth/gmail.settings.basic",
];
const google = (
  state: "pending" | "connected" | "failed",
  over: { reason?: string; detail?: string | null; missing_scopes?: Record<string, string[]> } = {},
): CoreEvent =>
  ({
    type: "google_auth", ts: TS, state, reason: null, detail: null, missing_scopes: {}, ...over,
  }) as CoreEvent;
const notices = (state: UiState) => state.messages.filter((m) => m.kind === "notice").map((m) => m.text);

describe("google sign-in", () => {
  it("starts idle", () => {
    expect(initialState().google).toBe("idle");
  });

  it("pending marks the attempt and adds no message", () => {
    const state = apply(google("pending"));

    expect(state.google).toBe("pending");
    expect(state.messages).toEqual([]);
  });

  it("connected adds one notice and ends the attempt", () => {
    const state = apply(google("pending"), google("connected"));

    expect(state.google).toBe("idle");
    expect(notices(state)).toEqual(["Google conectado"]);
    expect(state.messages).toHaveLength(1);
    expect(state.messages[0]).toMatchObject({ kind: "notice", label: "", agent: "system", open: false });
  });

  it("a partial grant names the service and suggests reconnecting", () => {
    const [text] = notices(apply(google("connected", { missing_scopes: { gmail: GMAIL } })));

    expect(text).toContain("Google conectado");
    expect(text).toContain("Gmail");
    expect(text).toMatch(/vuelve a conectar/i);
  });

  it("names every service missing permissions", () => {
    const [text] = notices(
      apply(google("connected", { missing_scopes: { calendar: ["c"], drive: ["d"] } })),
    );

    expect(text).toContain("Calendar");
    expect(text).toContain("Drive");
    expect(text).not.toContain("Gmail");
  });

  it("not configured names the variables and config/.env", () => {
    const [text] = notices(
      apply(google("failed", { reason: "not_configured", detail: "GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET" })),
    );

    expect(text).toContain("GOOGLE_CLIENT_ID");
    expect(text).toContain("GOOGLE_CLIENT_SECRET");
    expect(text).toContain("config/.env");
  });

  const replies = (state: UiState) => state.messages.filter((m) => m.kind === "agent").map((m) => m.text);

  it("a notice during a streamed reply neither duplicates nor splits it", () => {
    const state = apply(
      turnStarted(true),
      token("jarvis", "Hel"),
      google("failed", { reason: "timeout" }),
      token("jarvis", "lo"),
      turnResult("Hello"),
    );

    expect(replies(state)).toEqual(["Hello"]);
    expect(notices(state)).toHaveLength(1);
    expect(state.messages.some((m) => m.open)).toBe(false);
  });

  it("a notice between the last token and the result keeps a single reply", () => {
    const state = apply(turnStarted(true), token("jarvis", "Hello"), google("connected"), turnResult("Hello"));

    expect(replies(state)).toEqual(["Hello"]);
    expect(notices(state)).toEqual(["Google conectado"]);
  });

  const reasons: [string, RegExp][] = [
    ["locked", /PIN/],
    ["browser_unavailable", /navegador/],
    ["listener_unavailable", /puerto local/],
    ["denied", /cancelado/],
    ["authorization_failed", /autorización/],
    ["timeout", /tiempo/],
    ["exchange_failed", /rechazó/],
    ["no_refresh_token", /renovación/],
    ["write_failed", /guardar/],
    ["something_new", /something_new/],
  ];
  it.each(reasons)("failure %s has its Spanish notice and ends the attempt", (reason, text) => {
    const state = apply(google("pending"), google("failed", { reason }));

    expect(state.google).toBe("idle");
    expect(notices(state)).toHaveLength(1);
    expect(notices(state)[0]).toMatch(text);
  });

  it("a refused second attempt keeps the first pending and adds no notice", () => {
    const refused = apply(google("pending"), google("failed", { reason: "in_progress" }));

    expect(refused.google).toBe("pending");
    expect(refused.messages).toEqual([]);
    const done = reduce(refused, { kind: "event", event: google("connected"), now: NOW });
    expect(done.google).toBe("idle");
    expect(notices(done)).toEqual(["Google conectado"]);
  });
});

describe("resumed conversation history", () => {
  const history = (id: string, messages: { role: "user" | "assistant"; agent?: string; text: string }[]): CoreEvent =>
    ({ type: "conversation_history", ts: TS, id, messages }) as CoreEvent;
  const shown = (state: UiState) => state.messages.map((m) => [m.kind, m.agent, m.label, m.text, m.open]);

  it("replaces the chat with user and agent bubbles followed by the resume notice", () => {
    const state = apply(
      { kind: "sent", text: "Antes" }, turnResult("Respuesta previa"),
      { kind: "conversation_selected", id: "old" },
      history("old", [
        { role: "user", text: "Hola" },
        { role: "assistant", agent: "jarvis", text: "Buenas **tardes**" },
        { role: "assistant", agent: "viernes", text: "Hecho" },
      ]),
    );
    expect(shown(state)).toEqual([
      ["user", "user", "Tú", "Hola", false],
      ["agent", "jarvis", "Jarvis", "Buenas **tardes**", false],
      ["agent", "viernes", "Viernes", "Hecho", false],
      ["notice", "system", "", "Conversación reanudada", false],
    ]);
    expect(state.messages.map((m) => m.colour)).toEqual(["#6B7280", "#2F6FED", "#2E9E5B", "#6B7280"]);
    expect(new Set(state.messages.map((m) => m.id)).size).toBe(4);
    expect(state.nextId).toBe(Math.max(...state.messages.map((m) => m.id)) + 1);
  });

  it("shows only the notice for an empty history", () => {
    const state = apply({ kind: "conversation_selected", id: "old" }, history("old", []));
    expect(shown(state)).toEqual([["notice", "system", "", "Conversación reanudada", false]]);
  });

  it("ignores history for a conversation that is not being resumed", () => {
    const resumed = apply({ kind: "conversation_selected", id: "b" });
    expect(reduce(resumed, { kind: "event", event: history("a", [{ role: "user", text: "x" }]), now: NOW })).toBe(resumed);
    expect(apply(history("a", [{ role: "user", text: "x" }])).messages).toEqual([]);
  });

  it("confirms the resume so a later resume error does not roll the selection back", () => {
    const state = apply(
      { kind: "conversation_selected", id: "old" }, history("old", []), error("resume_conversation"),
    );
    expect(state.activeConversationId).toBe("old");
    expect(state.pendingResume).toBeNull();
  });

  it("lets the next turn stream after the history", () => {
    const state = apply(
      { kind: "conversation_selected", id: "old" },
      history("old", [{ role: "assistant", agent: "jarvis", text: "Previa" }]),
      token("jarvis", "Nueva"),
    );
    expect(state.messages.filter((m) => m.kind === "agent").map((m) => m.text)).toEqual(["Previa", "Nueva"]);
  });
});

describe("assistant model", () => {
  it("is unknown at start and keeps the latest name", () => {
    expect(initialState().assistantModel).toBeNull();
    const model = (name: string): CoreEvent => ({ type: "assistant_model", ts: TS, name }) as CoreEvent;
    expect(apply(model("claude-haiku-5-5"), model("claude-opus-5-5")).assistantModel).toBe("claude-opus-5-5");
  });
});
