import type {
  AuthEvent,
  ConversationHistoryEvent,
  CoreEvent,
  ConversationSummary,
  GoogleAccountEvent,
  GoogleAuthEvent,
  NeedsConfirmationEvent,
  ReplyMode,
  VoiceStateName,
} from "../bridge/types";

export const AGENT_COLOURS: Record<string, string> = {
  jarvis: "#2F6FED",
  viernes: "#2E9E5B",
  edith: "#E0A100",
};
export const NEUTRAL = "#6B7280";
const VOICE_LABEL = "Tú (voz)";
const USER_LABEL = "Tú";
const RESUMED_NOTICE = "Conversación reanudada";

const PIN_MESSAGES: Record<string, string> = {
  start: "Introduzca el PIN de Edith para permitir tareas delegadas.",
  idle: "La sesión de Edith se ha bloqueado por inactividad. Introduzca el PIN.",
  wrong_pin: "PIN incorrecto.",
  backoff: "Demasiados intentos: espere antes de volver a probar.",
  no_lock_file:
    "No hay PIN de Edith: Tony funciona en modo solo conversación. " +
    "Ejecute `tony pin set` en una terminal para permitir tareas delegadas.",
};
const ASKING_PIN = new Set(["start", "idle", "wrong_pin", "backoff"]);

const MIC_TOOLTIPS: Record<Exclude<VoiceStateName, "unavailable">, string> = {
  loading: "Cargando los modelos de voz…",
  ready: "Pulse para decir una frase",
  listening: "Escuchando: pulse para parar",
};

const GOOGLE_SERVICES: Record<string, string> = { calendar: "Calendar", gmail: "Gmail", drive: "Drive" };
const GOOGLE_FAILURES: Record<string, string> = {
  locked: "Desbloquea Edith con el PIN antes de conectar con Google.",
  browser_unavailable: "No se pudo abrir el navegador para conectar con Google.",
  listener_unavailable: "No se pudo abrir el puerto local para recibir la autorización de Google.",
  denied: "Has cancelado el permiso en Google.",
  authorization_failed: "Google no completó la autorización.",
  timeout: "Se agotó el tiempo esperando la autorización de Google.",
  exchange_failed: "Google rechazó el intercambio del código de autorización.",
  no_refresh_token: "Google no devolvió un token de renovación; vuelve a conectar.",
  write_failed: "No se pudieron guardar las credenciales de Google.",
};

export type MessageKind = "user" | "agent" | "system" | "notice";
export type GoogleView = "idle" | "pending";

export interface ChatMessage {
  id: number;
  kind: MessageKind;
  agent: string;
  label: string;
  colour: string;
  text: string;
  open: boolean;
}

export type PinMode = "hidden" | "prompt" | "explain";

export interface PinView {
  mode: PinMode;
  message: string;
  /** Epoch milliseconds when the PIN can be typed again. */
  retryAt: number;
  canUnlock: boolean;
}

export interface UiState {
  messages: ChatMessage[];
  nextId: number;
  writes: boolean;
  turnInProgress: boolean;
  replyMode: ReplyMode;
  voice: { state: VoiceStateName; reason: string | null };
  confirmation: NeedsConfirmationEvent | null;
  pin: PinView;
  google: GoogleView;
  googleAccount: Omit<GoogleAccountEvent, "type">;
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  pendingResume: { previousId: string | null } | null;
  freshConversation: "awaiting_result" | "awaiting_list" | null;
  assistantModel: string | null;
}

export type UiAction =
  | { kind: "event"; event: CoreEvent; now: number }
  | { kind: "sent"; text: string }
  | { kind: "conversation_selected"; id: string | null }
  | { kind: "confirmation_answered" }
  | { kind: "pin_cancelled" }
  | { kind: "unlock_requested" };

export function initialState(): UiState {
  return {
    messages: [],
    nextId: 1,
    writes: true,
    turnInProgress: false,
    replyMode: "auto",
    voice: { state: "loading", reason: null },
    confirmation: null,
    pin: { mode: "hidden", message: "", retryAt: 0, canUnlock: false },
    google: "idle",
    googleAccount: { connected: false, name: null, picture: null },
    conversations: [],
    activeConversationId: null,
    pendingResume: null,
    freshConversation: null,
    assistantModel: null,
  };
}

export function micView(voice: UiState["voice"]): { enabled: boolean; label: string; tooltip: string } {
  const { state, reason } = voice;
  return {
    enabled: state === "ready" || state === "listening",
    label: state === "listening" ? "Escuchando…" : "Micrófono",
    tooltip: state === "unavailable" ? `Voz no disponible: ${reason}` : MIC_TOOLTIPS[state],
  };
}

function title(agent: string): string {
  return agent.charAt(0).toUpperCase() + agent.slice(1);
}

function closeAll(messages: ChatMessage[]): ChatMessage[] {
  return messages.some((m) => m.open) ? messages.map((m) => (m.open ? { ...m, open: false } : m)) : messages;
}

function append(state: UiState, messages: ChatMessage[], message: Omit<ChatMessage, "id" | "colour">): UiState {
  const added: ChatMessage = { ...message, id: state.nextId, colour: AGENT_COLOURS[message.agent] ?? NEUTRAL };
  return { ...state, messages: [...messages, added], nextId: state.nextId + 1 };
}

function addMessage(state: UiState, kind: MessageKind, agent: string, label: string, text: string, open = false): UiState {
  return append(state, closeAll(state.messages), { kind, agent, label, text, open });
}

// A notice leaves the streaming reply open so its later tokens and result still reach it.
function addNotice(state: UiState, text: string): UiState {
  return append(state, state.messages, { kind: "notice", agent: "system", label: "", text, open: false });
}

function growMessage(state: UiState, agent: string, text: string): UiState {
  const active = state.messages.find((m) => m.open);
  if (active === undefined || active.agent !== agent) {
    return addMessage(state, "agent", agent, title(agent), text, true);
  }
  const messages = state.messages.map((m) => (m === active ? { ...m, text: m.text + text } : m));
  return { ...state, messages };
}

function finishTurn(state: UiState, agent: string, text: string): UiState {
  const ended: UiState = {
    ...state, writes: true, turnInProgress: false, pendingResume: null,
    freshConversation: state.freshConversation === "awaiting_result" ? "awaiting_list" : state.freshConversation,
  };
  if (state.messages.some((m) => m.open)) {
    return { ...ended, messages: closeAll(state.messages) };
  }
  return text ? addMessage(ended, "agent", agent, title(agent), text) : ended;
}

function clearConfirmationOf(state: UiState, taskId: string): NeedsConfirmationEvent | null {
  return state.confirmation?.task_id === taskId ? null : state.confirmation;
}

function onAuth(state: UiState, event: AuthEvent, now: number): UiState {
  const mode: PinMode = ASKING_PIN.has(event.reason)
    ? "prompt"
    : event.reason === "no_lock_file"
      ? "explain"
      : "hidden";
  return {
    ...state,
    pin: {
      mode,
      message: PIN_MESSAGES[event.reason] ?? "",
      retryAt: now + event.retry_in_s * 1000,
      canUnlock: event.state === "locked",
    },
  };
}

function googleNotice(event: GoogleAuthEvent): string {
  if (event.state === "connected") {
    const lacking = Object.keys(event.missing_scopes).map((service) => GOOGLE_SERVICES[service] ?? service);
    return lacking.length === 0
      ? "Google conectado"
      : `Google conectado, pero a ${lacking.join(", ")} le faltan permisos: vuelve a conectar y concédelos.`;
  }
  if (event.reason === "not_configured") {
    return `Para conectar con Google falta ${event.detail} en config/.env.`;
  }
  return GOOGLE_FAILURES[event.reason ?? ""] ?? `No se pudo conectar con Google (${event.reason}).`;
}

function onGoogleAuth(state: UiState, event: GoogleAuthEvent): UiState {
  if (event.state === "pending") {
    return { ...state, google: "pending" };
  }
  // Refusing a second command says nothing about the attempt still running.
  if (event.reason === "in_progress") {
    return state;
  }
  return { ...addNotice(state, googleNotice(event)), google: "idle" };
}

function onHistory(state: UiState, event: ConversationHistoryEvent): UiState {
  if (event.id !== state.activeConversationId) {
    return state;
  }
  const cleared: UiState = { ...state, messages: [], pendingResume: null };
  const replayed = event.messages.reduce<UiState>(
    (next, message) => message.role === "user"
      ? addMessage(next, "user", "user", USER_LABEL, message.text)
      : addMessage(next, "agent", message.agent, title(message.agent), message.text),
    cleared,
  );
  return addNotice(replayed, RESUMED_NOTICE);
}

function onEvent(state: UiState, event: CoreEvent, now: number): UiState {
  switch (event.type) {
    case "turn_started":
      return { ...state, writes: event.writes, turnInProgress: true };
    case "token":
      return state.writes ? growMessage({ ...state, turnInProgress: true }, event.agent, event.text) : state;
    case "result":
      if (event.scope === "turn") {
        return finishTurn(state, event.agent, event.text);
      }
      return { ...state, confirmation: clearConfirmationOf(state, event.task_id) };
    case "transcript":
      return addMessage({ ...state, turnInProgress: true }, "user", "user", VOICE_LABEL, event.text);
    case "progress":
      return addMessage(state, "agent", event.agent, title(event.agent), event.text);
    case "error": {
      if (event.source === "resume_conversation") {
        return {
          ...addNotice(state, `Error (${event.source}): ${event.message}`),
          activeConversationId: state.pendingResume ? state.pendingResume.previousId : state.activeConversationId,
          pendingResume: null,
        };
      }
      const front = event.source === "front" || event.source === "send_message";
      const next = addMessage(state, "system", "system", "Tony", `Error (${event.source}): ${event.message}`);
      return front ? { ...next, writes: true, turnInProgress: false } : next;
    }
    case "reply_mode":
      return { ...state, replyMode: event.mode };
    case "voice_state":
      return { ...state, voice: { state: event.state, reason: event.reason } };
    case "tool_call":
      return { ...state, confirmation: clearConfirmationOf(state, event.task_id) };
    case "needs_confirmation":
      return { ...state, confirmation: event };
    case "auth":
      return onAuth(state, event, now);
    case "google_auth":
      return onGoogleAuth(state, event);
    case "google_account":
      return { ...state, googleAccount: { connected: event.connected, name: event.name, picture: event.picture } };
    case "conversation_history":
      return onHistory(state, event);
    case "assistant_model":
      return { ...state, assistantModel: event.name };
    case "conversations": {
      if (state.freshConversation !== "awaiting_list") {
        return { ...state, conversations: event.items };
      }
      // The core publishes history before a fresh conversation has a saved turn.
      // Only the refresh after its first turn result can identify the new thread.
      const newest = event.items.reduce<ConversationSummary | null>((latest, item) =>
        !latest || Date.parse(item.last_ts) > Date.parse(latest.last_ts) ? item : latest, null);
      return {
        ...state, conversations: event.items,
        activeConversationId: newest?.id ?? null,
        freshConversation: newest ? null : state.freshConversation,
      };
    }
    default:
      return state;
  }
}

export function reduce(state: UiState, action: UiAction): UiState {
  switch (action.kind) {
    case "event":
      return onEvent(state, action.event, action.now);
    case "sent":
      return addMessage({ ...state, turnInProgress: true }, "user", "user", USER_LABEL, action.text);
    case "conversation_selected": {
      const selected: UiState = {
        ...state, activeConversationId: action.id, messages: [], writes: true, turnInProgress: false,
        pendingResume: action.id === null ? null : { previousId: state.activeConversationId },
        freshConversation: action.id === null ? "awaiting_result" : null,
      };
      return action.id === null ? selected : addNotice(selected, RESUMED_NOTICE);
    }
    case "confirmation_answered":
      return { ...state, confirmation: null };
    case "pin_cancelled":
      return { ...state, pin: { ...state.pin, mode: "hidden" } };
    case "unlock_requested":
      return state.pin.canUnlock
        ? { ...state, pin: { ...state.pin, mode: "prompt", message: PIN_MESSAGES.start ?? "" } }
        : state;
  }
}
