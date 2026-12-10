/** Mirrors tony/core/events/core_events.py and tony/core/orchestrator/commands.py. */

export type ReplyMode = "auto" | "voice" | "text" | "both";
export type Origin = "text" | "voice";
export type VoiceStateName = "loading" | "ready" | "listening" | "unavailable";
export type AuthState = "locked" | "unlocked";
export type AuthReason =
  | "start"
  | "no_lock_file"
  | "wrong_pin"
  | "backoff"
  | "idle"
  | "cancelled"
  | "unlocked"
  | "not_required";
export type Verdict = "allow" | "confirm" | "deny";
export type UserDecision = "allow" | "deny" | "timeout";
export type Outcome = "ok" | "error" | "timeout" | "cancelled";
export type ConfirmDecision = "allow" | "deny" | "always";

interface Base {
  ts: string;
}

export interface TokenEvent extends Base {
  type: "token";
  agent: string;
  text: string;
}
export interface ProgressEvent extends Base {
  type: "progress";
  agent: string;
  text: string;
}
export interface TaskStartedEvent extends Base {
  type: "task_started";
  task_id: string;
  agent: string;
  objetivo: string;
  origin?: "routine";
}
export interface ToolCallEvent extends Base {
  type: "tool_call";
  task_id: string;
  agent: string;
  tool: string;
  args_preview: string;
  verdict: Verdict;
  rule: string;
  user_decision: UserDecision | null;
}
export interface NeedsConfirmationEvent extends Base {
  type: "needs_confirmation";
  task_id: string;
  tool: string;
  args_preview: string;
  question: string;
  allow_always: boolean;
  approval_id?: string;
  args_digest?: string;
  policy_version?: string;
  expires_at?: string;
  preview?: Record<string, string | number>;
}
export interface TaskResultEvent extends Base {
  type: "result";
  scope: "task";
  task_id: string;
  agent: string;
  outcome: Outcome;
  result: { resumen: string; [key: string]: unknown };
  input_tokens: number;
  output_tokens: number;
  elapsed_ms: number;
}
export interface TurnResultEvent extends Base {
  type: "result";
  scope: "turn";
  agent: string;
  text: string;
  reply_mode: ReplyMode;
}
export interface TokenAlertEvent extends Base {
  type: "token_alert";
  task_id: string;
  total_tokens: number;
  limit: number;
}
export interface McpStatusEvent extends Base {
  type: "mcp_status";
  agent: string;
  server: string;
  up: boolean;
  reason: string | null;
}
export interface ErrorEvent extends Base {
  type: "error";
  source: string;
  message: string;
}
export interface AuthEvent extends Base {
  type: "auth";
  state: AuthState;
  reason: AuthReason;
  retry_in_s: number;
}
export interface ReplyModeEvent extends Base {
  type: "reply_mode";
  mode: ReplyMode;
}
export interface TurnStartedEvent extends Base {
  type: "turn_started";
  agent: string;
  origin: Origin;
  reply_mode: ReplyMode;
  speaks: boolean;
  writes: boolean;
}
export interface TranscriptEvent extends Base {
  type: "transcript";
  text: string;
}
export interface VoiceStateEvent extends Base {
  type: "voice_state";
  state: VoiceStateName;
  reason: string | null;
}

export type GoogleAuthState = "pending" | "connected" | "failed";
export interface GoogleAuthEvent extends Base {
  type: "google_auth";
  state: GoogleAuthState;
  reason: string | null;
  detail: string | null;
  missing_scopes: Record<string, string[]>;
}

/** Profile snapshots have no timestamp; pictures are local data URLs, never remote URLs. */
export interface GoogleAccountEvent {
  type: "google_account";
  connected: boolean;
  name: string | null;
  picture: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  message_count: number;
  last_ts: string;
}

export interface ConversationsEvent extends Base {
  type: "conversations";
  items: ConversationSummary[];
}

export type HistoryMessage =
  | { role: "user"; text: string }
  | { role: "assistant"; agent: string; text: string };

export interface ConversationHistoryEvent extends Base {
  type: "conversation_history";
  id: string;
  messages: HistoryMessage[];
}

export interface AssistantModelEvent extends Base {
  type: "assistant_model";
  name: string;
}

export type CoreEvent =
  | TokenEvent
  | ProgressEvent
  | TaskStartedEvent
  | ToolCallEvent
  | NeedsConfirmationEvent
  | TaskResultEvent
  | TurnResultEvent
  | TokenAlertEvent
  | McpStatusEvent
  | ErrorEvent
  | AuthEvent
  | ReplyModeEvent
  | TurnStartedEvent
  | TranscriptEvent
  | VoiceStateEvent
  | GoogleAuthEvent
  | GoogleAccountEvent
  | ConversationsEvent
  | ConversationHistoryEvent
  | AssistantModelEvent;

export type Command =
  | { type: "send_message"; text: string; origin?: Origin }
  | { type: "confirm"; task_id: string; decision: ConfirmDecision; approval_id?: string }
  | { type: "set_mode"; mode: ReplyMode }
  | { type: "unlock"; pin: string | null }
  | { type: "listen" }
  | { type: "stop_listening" }
  | { type: "connect_google" }
  | { type: "list_conversations" }
  | { type: "resume_conversation"; id: string }
  /** Requires backend support: start a fresh conversation context. */
  | { type: "new_conversation" };

export type ResizeEdge = "top" | "bottom" | "left" | "right" | "top-left" | "top-right" | "bottom-left" | "bottom-right";

/** The window's own chrome, since the OS no longer draws a titlebar (see WindowControls). */
export interface WindowBridge {
  minimize(): void;
  toggleMaximize(): void;
  close(): void;
  startMove(): void;
  startResize(edge: ResizeEdge): void;
}

/** What the page needs from the desktop window. */
export interface TonyBridge {
  /** Attach the event handler; the first call announces the page as ready. */
  onEvent(handler: (event: CoreEvent) => void): void;
  onFocusConfirmation(handler: () => void): void;
  send(command: Command): void;
  /** Present only inside the desktop window, never in a plain browser tab. */
  window: WindowBridge | null;
}
