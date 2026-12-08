import inspect

from tony.core.orchestrator.ports import DiscardSink, EventSink


def test_discard_sink_accepts_any_event_and_returns_nothing():
    sink: EventSink = DiscardSink()
    assert sink.emit({"type": "token", "text": "Hola"}) is None


def test_discard_sink_matches_the_event_sink_signature():
    expected = inspect.signature(EventSink.emit)
    assert inspect.signature(DiscardSink.emit) == expected
