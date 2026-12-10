import asyncio
import dataclasses
import os
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tony.core.automation.host import RunningScheduler, start_scheduler
from tony.core.clarification.broker import ClarificationBroker
from tony.core.config.reload import ChangeStream, live_config
from tony.core.config.secrets import load_variables, masker_for
from tony.core.config.settings import VoiceSettings, load_config
from tony.core.config.watcher import watch_config
from tony.core.events import core_events
from tony.core.events.core_events import Event, MaskingPublisher, Origin, Publisher
from tony.core.google.client import GoogleClient, MissingClient, client_from
from tony.core.google.defaults import default_ports
from tony.core.google.files import GoogleFiles, WriteFailed
from tony.core.google.flow import DEFAULT_TIMEOUT, Connected, Failed, connect
from tony.core.google.ports import GooglePorts
from tony.core.google.profile import Profile
from tony.core.google.servers import locally_usable
from tony.core.guard.broker import ConfirmationBroker
from tony.core.guard.pin import PinStore
from tony.core.guard.policy import load_policy_with_version
from tony.core.guard.session import AuthStatus, EdithSession, SessionGate
from tony.core.guard.unlock_expiry import UnlockExpiry
from tony.core.memory.actions import ActionJournal, open_for_host
from tony.core.memory.history import HistoryStore
from tony.core.memory.undo import UndoStore
from tony.core.orchestrator.agents import AgentSlots, resolve_slots
from tony.core.orchestrator.commands import (
    AnswerClarification,
    Cancel,
    Command,
    Confirm,
    ConnectGoogle,
    DeleteConversation,
    InvalidCommand,
    ListConversations,
    Listen,
    NewConversation,
    ResumeConversation,
    SendMessage,
    SetMode,
    Stop,
    StopListening,
    Unlock,
    parse_command,
)
from tony.core.orchestrator.conversation import Conversation
from tony.core.orchestrator.front_tools import WAITING_AFTER_S
from tony.core.orchestrator.natives import NATIVE_TOOLS
from tony.core.orchestrator.ports import ChatEngine, ModelEngine
from tony.core.orchestrator.runner import RunDeps, WordingFactory
from tony.core.voice.service import VoiceCast, VoiceService

VOICE_NOT_CONFIGURED = "voice is not configured"


class DesktopPinPrompt:
    """PinPrompt for the desktop: publishes the auth state and waits for the next unlock."""

    def __init__(self, publish: Publisher) -> None:
        self._publish = publish
        self._waiting: asyncio.Future[str | None] | None = None

    async def request(self, status: AuthStatus) -> str | None:
        self._publish(core_events.auth(*status))
        self._waiting = asyncio.get_running_loop().create_future()
        try:
            return await self._waiting
        finally:
            self._waiting = None

    def answer(self, pin: str | None) -> bool:
        if self._waiting is None or self._waiting.done():
            return False
        self._waiting.set_result(pin)
        return True


class CoreRuntime:
    """The desktop core: JSON commands in, core events out, one front-agent turn at a time.

    Every failure is published as an `error` event; nothing a command does stops the loop.
    """

    def __init__(
        self,
        root: Path,
        publish: Publisher,
        *,
        chat_engine: ChatEngine,
        engine: ModelEngine,
        wording: WordingFactory | None = None,
        environ: Mapping[str, str] = os.environ,
        monotonic: Callable[[], float] = time.monotonic,
        waiting_after_s: float = WAITING_AFTER_S,
        changes: ChangeStream = watch_config,
        voice: VoiceService | None = None,
        google_ports: Callable[[], GooglePorts] = default_ports,
        google_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        google_timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._root = root
        self._publish = publish
        self._chat_engine = chat_engine
        self._engine = engine
        self._wording = wording
        self._environ = environ
        self._monotonic = monotonic
        self._waiting_after_s = waiting_after_s
        self._changes = changes
        self.voice = voice
        self._google_ports = google_ports
        self._google_clock = google_clock
        self._google_timeout = google_timeout
        self._google_attempt: asyncio.Task[None] | None = None
        # Held for each turn; the Google sign-in writes credentials only between turns.
        self._turn_gate = asyncio.Lock()
        self._stop_watching = asyncio.Event()
        self._commands: asyncio.Queue[Any] = asyncio.Queue()
        self._turns: asyncio.Queue[tuple[str, Origin]] = asyncio.Queue()
        self._background: list[asyncio.Task[None]] = []
        self._turn: asyncio.Task[str | None] | None = None
        self._startup_error = "the core did not start"
        self.conversation: Conversation | None = None
        self.history: HistoryStore | None = None
        self.journal: ActionJournal | None = None
        self.scheduler: RunningScheduler | None = None

    def submit(self, raw: Any) -> None:
        self._commands.put_nowait(raw)

    async def serve(self) -> None:
        self._start()
        try:
            while True:
                raw = await self._commands.get()
                try:
                    command = parse_command(raw)
                except InvalidCommand as error:
                    self._publish(core_events.error(error.command_type, str(error)))
                    continue
                if isinstance(command, Stop):
                    return
                try:
                    self._dispatch(command)
                except Exception as error:
                    self._publish(core_events.error(command.type, _describe(error)))
        finally:
            await self._shutdown()

    def _start(self) -> None:
        try:
            config = load_config(self._root)
            slots = resolve_slots(self._root, config)
            policy, policy_version = load_policy_with_version(self._root, config.guard)
        except Exception as error:
            self._startup_error = _describe(error)
            self._publish(core_events.error("startup", self._startup_error))
            return
        variables = load_variables(self._root, self._environ)
        masker = masker_for(variables)
        ui_publish = MaskingPublisher(masker, self._publish)
        self._publish = ui_publish if self.voice is None else _fan_out(ui_publish, self.voice)
        self.broker = ConfirmationBroker(self._root, config.guard, self._publish)
        self.clarifications = ClarificationBroker(self._publish)
        self.session = EdithSession(
            policy.auth,
            PinStore(self._root),
            monotonic=self._monotonic,
            expiry=UnlockExpiry(self._root),
        )
        live = live_config(
            self._root,
            config.guard,
            policy,
            native_tools=NATIVE_TOOLS.keys(),
            environ=self._environ,
            publish=self._publish,
            policy_version=policy_version,
        )
        self.pin_prompt = DesktopPinPrompt(self._publish)
        gate = SessionGate(
            self.session,
            self.pin_prompt,
            timeout_s=policy.limits.confirm_timeout_s,
            on_change=lambda status: self._publish(core_events.auth(*status)),
        )
        self.journal = open_for_host(self._root, masker)
        deps = RunDeps(
            root=self._root,
            engine=self._engine,
            confirmer=self.broker,
            clarifier=self.clarifications,
            wording=self._wording,
            environ=self._environ,
            monotonic=self._monotonic,
            publish=self._publish,
            policy_source=live.policy,
            tool_specs=live.tools,
            journal=self.journal,
            snapshots=UndoStore(self._root),
        )
        self.history = HistoryStore(self._root, masker)
        self.conversation = Conversation(
            slots=slots,
            config=config,
            deps=deps,
            chat_engine=self._chat_engine,
            gate=gate,
            history=self.history,
            conversation_id=uuid.uuid4().hex,
            waiting_after_s=self._waiting_after_s,
            voice_ready=self._voice_ready,
        )
        self.scheduler = start_scheduler(
            deps,
            worker=slots.worker.name,
            unlocked=lambda: self.session.unlocked,
            masker=masker,
            publish=self._publish,
        )
        self._start_voice(config.voice, slots, ui_publish)
        self._publish(core_events.auth(*self.session.status))
        self._publish(core_events.reply_mode(self.conversation.reply_mode()))
        self._publish(core_events.assistant_model(config.resolve_model(slots.front.spec.model)))
        self._publish(
            _google_account(
                GoogleFiles.under_home(Path(variables.values["HOME"])), client_from(variables)
            )
        )
        self._background += [
            asyncio.create_task(self._answer_turns()),
            asyncio.create_task(
                live.reloader.run(self._changes(self._root, config.guard, self._stop_watching))
            ),
        ]

    def _voice_ready(self) -> bool:
        return self.voice is not None and self.voice.ready

    def _start_voice(self, settings: VoiceSettings, slots: AgentSlots, publish: Publisher) -> None:
        if self.voice is None:
            return
        cast = VoiceCast(
            front=slots.front.name,
            front_voice=slots.front.spec.voice.tts,
            worker_voice=slots.worker.spec.voice.tts,
            guard_voice=slots.guard.spec.voice.tts,
        )
        self.voice.start(
            settings,
            cast,
            publish=publish,
            submit=self.submit,
            post=asyncio.get_running_loop().call_soon_threadsafe,
        )

    def _dispatch(self, command: Command) -> None:
        if self.conversation is None:
            raise RuntimeError(f"the core is not ready: {self._startup_error}")
        if isinstance(command, SendMessage):
            self._turns.put_nowait((command.text, command.origin))
        elif isinstance(command, Confirm):
            self.broker.answer(command.task_id, command.decision, command.approval_id)
        elif isinstance(command, AnswerClarification):
            self.clarifications.answer(command.request_id, command.answer)
        elif isinstance(command, Cancel):
            self._cancel_turn()
        elif isinstance(command, SetMode):
            self.conversation.preferences.set_reply_mode(command.mode)
            self._publish(core_events.reply_mode(command.mode))
        elif isinstance(command, Unlock):
            self._unlock(command.pin)
        elif isinstance(command, Listen):
            self._require_voice().listen()
        elif isinstance(command, StopListening) and self.voice is not None:
            self.voice.stop_listening()
        elif isinstance(command, ListConversations):
            self._publish_conversations()
        elif isinstance(command, ResumeConversation):
            self._resume(command.id)
        elif isinstance(command, DeleteConversation):
            self._delete(command.id)
        elif isinstance(command, ConnectGoogle):
            self._connect_google()
        elif isinstance(command, NewConversation):
            self.conversation.resume(uuid.uuid4().hex)
            self._publish_conversations()

    def _connect_google(self) -> None:
        self.conversation.note_activity()
        if not self.session.unlocked:
            self._publish(core_events.google_auth("failed", reason="locked"))
            return
        if self._google_attempt is not None and not self._google_attempt.done():
            self._publish(core_events.google_auth("failed", reason="in_progress"))
            return
        variables = load_variables(self._root, self._environ)
        client = client_from(variables)
        if isinstance(client, MissingClient):
            self._publish(
                core_events.google_auth("failed", reason="not_configured", detail=client.detail)
            )
            return
        files = GoogleFiles.under_home(Path(variables.values["HOME"]))
        self._google_attempt = asyncio.create_task(self._sign_in_to_google(client, files))

    async def _sign_in_to_google(self, client: GoogleClient, files: GoogleFiles) -> None:
        try:
            result = await self._google_flow(client)
        except Exception:
            result = Failed("authorization_failed")
        if isinstance(result, Connected):
            async with self._turn_gate:
                try:
                    files.write(client, result.token, self._google_clock(), result.profile)
                except WriteFailed:
                    result = Failed("write_failed")
        if isinstance(result, Failed):
            self._publish(
                core_events.google_auth("failed", reason=result.reason, detail=result.detail)
            )
            return
        self._publish(core_events.google_auth("connected", missing_scopes=result.missing))
        self._publish(_google_account(files, client))

    async def _google_flow(self, client: GoogleClient) -> Connected | Failed:
        loop = asyncio.get_running_loop()
        ports = self._google_ports()
        pending = core_events.google_auth("pending")

        def browser(url: str) -> bool:
            opened = ports.browser(url)
            if opened:
                loop.call_soon_threadsafe(self._publish, pending)
            return opened

        return await _in_daemon_thread(
            lambda: connect(
                client,
                dataclasses.replace(ports, browser=browser),
                clock=self._google_clock,
                timeout=self._google_timeout,
            )
        )

    def _publish_conversations(self) -> None:
        assert self.history is not None
        self._publish(core_events.conversations(self.history.list_conversations()))

    def _resume(self, conversation_id: str) -> None:
        assert self.conversation is not None and self.history is not None
        if not self.history.has_conversation(conversation_id):
            raise LookupError(f"unknown conversation {conversation_id}")
        self.conversation.resume(conversation_id)
        self._publish(
            core_events.conversation_history(
                conversation_id, self.history.display_history(conversation_id)
            )
        )

    def _delete(self, conversation_id: str) -> None:
        assert self.history is not None
        if not self.history.delete_conversation(conversation_id):
            raise LookupError(f"unknown conversation {conversation_id}")
        self._publish_conversations()

    def _require_voice(self) -> VoiceService:
        if self.voice is None:
            raise RuntimeError(VOICE_NOT_CONFIGURED)
        return self.voice

    def _unlock(self, pin: str | None) -> None:
        if self.pin_prompt.answer(pin):
            return
        status = self.session.cancel() if pin is None else self.session.attempt(pin)
        self._publish(core_events.auth(*status))

    def _cancel_turn(self) -> None:
        if self.voice is not None:
            self.voice.stop_speaking()
            self.voice.stop_listening()
        self.broker.cancel()
        self.clarifications.cancel()
        if self._turn is not None:
            self._turn.cancel()

    async def _answer_turns(self) -> None:
        assert self.conversation is not None
        while True:
            text, origin = await self._turns.get()
            async with self._turn_gate:
                self._turn = asyncio.create_task(self.conversation.handle(text, origin))
                [outcome] = await asyncio.gather(self._turn, return_exceptions=True)
                self._turn = None
            if isinstance(outcome, Exception):
                self._publish(core_events.error("send_message", _describe(outcome)))

    async def _shutdown(self) -> None:
        self._stop_watching.set()
        if self._turn is not None:
            self._turn.cancel()
        if self._google_attempt is not None:
            self._google_attempt.cancel()
        for task in self._background:
            task.cancel()
        with suppress(asyncio.CancelledError):
            await asyncio.gather(*self._background, return_exceptions=True)
        if self.scheduler is not None:
            await self.scheduler.stop()
        if self.history is not None:
            self.history.close()
        if self.journal is not None:
            self.journal.close()
        if self.voice is not None:
            self.voice.close()


def _google_account(files: GoogleFiles, client: GoogleClient | MissingClient) -> Event:
    if not locally_usable(files, client):
        return core_events.google_account(False, None, None)
    profile = files.read_profile() or Profile(name=None, picture=None)
    return core_events.google_account(True, profile.name, profile.picture)


def _fan_out(ui_publish: Publisher, voice: VoiceService) -> Publisher:
    """Every event reaches the UI first, then the voice service; a voice failure is published
    as an `error` and never stops the event from reaching the UI."""

    def publish(event: Event) -> None:
        ui_publish(event)
        try:
            voice.observe(event)
        except Exception as error:
            ui_publish(core_events.error("voice", _describe(error)))

    return publish


async def _in_daemon_thread[T](work: Callable[[], T]) -> T:
    """Like `asyncio.to_thread`, but a daemon thread: an open browser wait (up to 300 s)
    must not keep the app from exiting."""
    loop = asyncio.get_running_loop()
    future: asyncio.Future[T] = loop.create_future()

    def settle(result: T | None, error: BaseException | None) -> None:
        if future.done():
            return
        if error is None:
            future.set_result(result)  # type: ignore[arg-type]
        else:
            future.set_exception(error)

    def run() -> None:
        try:
            outcome: tuple[T | None, BaseException | None] = (work(), None)
        except BaseException as error:
            outcome = (None, error)
        with suppress(RuntimeError):
            loop.call_soon_threadsafe(settle, *outcome)

    threading.Thread(target=run, daemon=True).start()
    return await future


def _describe(error: BaseException) -> str:
    return str(error) or type(error).__name__
