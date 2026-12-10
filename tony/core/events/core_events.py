import dataclasses
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Literal

from tony.core.config.placeholders import SecretMasker
from tony.core.events.log_events import Outcome, TaskOrigin
from tony.core.events.messages import Ruling, TaskResult
from tony.core.logging.task_log import Clock, utc_now
from tony.core.memory.history import ConversationSummary, StoredMessage

Event = dict[str, Any]
Publisher = Callable[[Event], None]
ReplyMode = Literal["auto", "voice", "text", "both"]
Origin = Literal["text", "voice"]
VoiceState = Literal["loading", "ready", "listening", "unavailable"]
AuthState = Literal["locked", "unlocked"]
GoogleAuthState = Literal["pending", "connected", "failed"]
AuthReason = Literal[
    "start",
    "no_lock_file",
    "wrong_pin",
    "backoff",
    "idle",
    "cancelled",
    "unlocked",
    "not_required",
]


def no_op(event: Event) -> None:
    return None


class MaskingPublisher:
    def __init__(self, masker: SecretMasker, inner: Publisher) -> None:
        self._masker = masker
        self._inner = inner

    def __call__(self, event: Event) -> None:
        self._inner(self._masker.mask_json(event))


def _event(kind: str, clock: Clock, **fields: Any) -> Event:
    return {"type": kind, "ts": clock().astimezone(UTC).isoformat(), **fields}


def token(agent: str, text: str, *, clock: Clock = utc_now) -> Event:
    return _event("token", clock, agent=agent, text=text)


def progress(agent: str, text: str, *, clock: Clock = utc_now) -> Event:
    return _event("progress", clock, agent=agent, text=text)


def task_started(
    task_id: str,
    agent: str,
    objetivo: str,
    *,
    origin: TaskOrigin | None = None,
    clock: Clock = utc_now,
) -> Event:
    extra = {} if origin is None else {"origin": origin}
    return _event("task_started", clock, task_id=task_id, agent=agent, objetivo=objetivo, **extra)


def tool_call(
    task_id: str,
    agent: str,
    tool: str,
    args_preview: str,
    ruling: Ruling,
    *,
    clock: Clock = utc_now,
) -> Event:
    return _event(
        "tool_call",
        clock,
        task_id=task_id,
        agent=agent,
        tool=tool,
        args_preview=args_preview,
        **ruling.model_dump(),
    )


def needs_confirmation(
    task_id: str,
    tool: str,
    args_preview: str,
    question: str,
    allow_always: bool,
    *,
    approval_id: str | None = None,
    args_digest: str | None = None,
    policy_version: str | None = None,
    expires_at: datetime | None = None,
    preview: dict[str, str | int] | None = None,
    clock: Clock = utc_now,
) -> Event:
    approval = {
        "approval_id": approval_id,
        "args_digest": args_digest,
        "policy_version": policy_version,
        "expires_at": expires_at and expires_at.astimezone(UTC).isoformat(),
        "preview": preview or None,
    }
    return _event(
        "needs_confirmation",
        clock,
        task_id=task_id,
        tool=tool,
        args_preview=args_preview,
        question=question,
        allow_always=allow_always,
        **{name: value for name, value in approval.items() if value is not None},
    )


def clarification_requested(
    request_id: str,
    task_id: str,
    agent: str,
    question: str,
    options: list[str],
    *,
    clock: Clock = utc_now,
) -> Event:
    return _event(
        "clarification_requested",
        clock,
        request_id=request_id,
        task_id=task_id,
        agent=agent,
        question=question,
        options=options,
    )


def task_result(
    task_id: str,
    agent: str,
    outcome: Outcome,
    result: TaskResult,
    *,
    input_tokens: int,
    output_tokens: int,
    elapsed_ms: int,
    clock: Clock = utc_now,
) -> Event:
    return _event(
        "result",
        clock,
        scope="task",
        task_id=task_id,
        agent=agent,
        outcome=outcome,
        result=result.model_dump(mode="json"),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        elapsed_ms=elapsed_ms,
    )


def turn_result(agent: str, text: str, reply_mode: ReplyMode, *, clock: Clock = utc_now) -> Event:
    return _event("result", clock, scope="turn", agent=agent, text=text, reply_mode=reply_mode)


def token_alert(task_id: str, *, total_tokens: int, limit: int, clock: Clock = utc_now) -> Event:
    return _event("token_alert", clock, task_id=task_id, total_tokens=total_tokens, limit=limit)


def mcp_status(
    agent: str, server: str, *, up: bool, reason: str | None, clock: Clock = utc_now
) -> Event:
    return _event("mcp_status", clock, agent=agent, server=server, up=up, reason=reason)


def error(source: str, message: str, *, clock: Clock = utc_now) -> Event:
    return _event("error", clock, source=source, message=message)


def auth(state: AuthState, reason: AuthReason, retry_in_s: int, *, clock: Clock = utc_now) -> Event:
    return _event("auth", clock, state=state, reason=reason, retry_in_s=retry_in_s)


def reply_mode(mode: ReplyMode, *, clock: Clock = utc_now) -> Event:
    return _event("reply_mode", clock, mode=mode)


def turn_started(
    agent: str,
    origin: Origin,
    reply_mode: ReplyMode,
    *,
    speaks: bool,
    writes: bool,
    clock: Clock = utc_now,
) -> Event:
    return _event(
        "turn_started",
        clock,
        agent=agent,
        origin=origin,
        reply_mode=reply_mode,
        speaks=speaks,
        writes=writes,
    )


def transcript(text: str, *, clock: Clock = utc_now) -> Event:
    return _event("transcript", clock, text=text)


def voice_state(state: VoiceState, reason: str | None = None, *, clock: Clock = utc_now) -> Event:
    return _event("voice_state", clock, state=state, reason=reason)


def conversations(items: list[ConversationSummary], *, clock: Clock = utc_now) -> Event:
    return _event("conversations", clock, items=[dataclasses.asdict(item) for item in items])


def google_auth(
    state: GoogleAuthState,
    *,
    reason: str | None = None,
    detail: str | None = None,
    missing_scopes: dict[str, list[str]] | None = None,
    clock: Clock = utc_now,
) -> Event:
    return _event(
        "google_auth",
        clock,
        state=state,
        reason=reason,
        detail=detail,
        missing_scopes=missing_scopes or {},
    )


def google_account(
    connected: bool, name: str | None, picture: str | None, *, clock: Clock = utc_now
) -> Event:
    return _event("google_account", clock, connected=connected, name=name, picture=picture)


def conversation_history(
    conversation_id: str, messages: list[StoredMessage], *, clock: Clock = utc_now
) -> Event:
    return _event(
        "conversation_history",
        clock,
        id=conversation_id,
        messages=[_history_item(message) for message in messages],
    )


def _history_item(message: StoredMessage) -> dict[str, str]:
    if message.role == "user":
        return {"role": "user", "text": message.content}
    return {"role": "assistant", "agent": message.agent, "text": message.content}


def assistant_model(name: str, *, clock: Clock = utc_now) -> Event:
    return _event("assistant_model", clock, name=name)
