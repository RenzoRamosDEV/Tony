import json

import pytest

from tony.apps.desktop.page_bridge import PageBridge
from tony.core.events import core_events as ev


class Page:
    def __init__(self, bridge):
        self.received = []
        bridge.event.connect(lambda text: self.received.append(json.loads(text)))


@pytest.fixture
def made(qapp):
    submitted, reported = [], []
    bridge = PageBridge(submitted.append, reported.append)
    return bridge, Page(bridge), submitted, reported


def test_events_before_ready_are_not_emitted(made):
    bridge, page, *_ = made
    bridge.publish(ev.token("jarvis", "Hola"))
    assert page.received == []


def test_ready_replays_the_snapshot_then_forwards_live_events_in_order(made):
    bridge, page, *_ = made
    voice = ev.voice_state("loading")
    auth = ev.auth("locked", "start", 0)
    mode = ev.reply_mode("text")
    pending = ev.needs_confirmation("t1", "filesystem.delete_file", "{}", "¿Borrar?", True)
    for event in [voice, ev.mcp_status("viernes", "filesystem", up=True, reason=None), auth]:
        bridge.publish(event)
    for event in [mode, pending, ev.token("jarvis", "perdido")]:
        bridge.publish(event)
    bridge.ready()
    live = [ev.token("jarvis", "Hola"), ev.voice_state("ready")]
    for event in live:
        bridge.publish(event)
    assert page.received == [voice, mode, auth, pending, *live]


def test_events_reach_the_page_as_unchanged_json_text(made):
    bridge, *_ = made
    texts = []
    bridge.event.connect(texts.append)
    bridge.ready()
    event = ev.token("jarvis", "¿Qué tal, señor?")
    bridge.publish(event)
    assert [json.loads(text) for text in texts] == [event]


def test_voice_levels_are_forwarded_live_but_not_replayed(made):
    bridge, page, *_ = made
    bridge.publish(ev.voice_level("input", 0.4))
    bridge.ready()
    level = ev.voice_level("output", 0.6)
    bridge.publish(level)
    assert page.received == [level]


def test_a_second_ready_replays_again(made):
    bridge, page, *_ = made
    state = ev.reply_mode("voice")
    bridge.publish(state)
    bridge.ready()
    bridge.ready()
    assert page.received == [state, state]


def test_accepted_commands_are_submitted(made):
    bridge, page, submitted, reported = made
    bridge.ready()
    bridge.send('{"type": "confirm", "task_id": "t1", "decision": "allow"}')
    assert submitted == [{"type": "confirm", "task_id": "t1", "decision": "allow"}]
    assert page.received == [] and reported == []


def test_rejected_commands_are_shown_and_reported_but_not_submitted(made):
    bridge, page, submitted, reported = made
    bridge.ready()
    bridge.send('{"type": "stop"}')
    assert submitted == []
    [error] = page.received
    assert (error["type"], error["source"]) == ("error", "stop")
    assert reported == [error]


def test_bridge_has_no_audit_slot(qapp):
    bridge = PageBridge(lambda command: None, lambda event: None)
    assert not hasattr(bridge, "auditToday")
