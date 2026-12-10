import asyncio

import pytest

from tests.core.orchestrator.test_runtime import Harness, home_for
from tests.core.orchestrator.tony_home import set_config
from tests.fakes.fake_chat import FakeChatEngine
from tests.fakes.fake_engine import FakeModelEngine
from tony.core.orchestrator.runtime import CoreRuntime

home_dir = pytest.fixture(autouse=True)(
    lambda tmp_path, monkeypatch: monkeypatch.setenv("HOME", str(tmp_path))
)


def seed(harness, conversation_id, *messages):
    for role, content in messages:
        harness.runtime.history.add(conversation_id, role, "jarvis", content)


async def test_resume_publishes_the_history_after_switching(tmp_path):
    home, _ = home_for(tmp_path)

    async with Harness(home) as harness:
        seed(harness, "old", ("user", "Hola"), ("assistant", "Buenas"), ("assistant", "  "))
        harness.send(type="resume_conversation", id="old")
        [event] = await harness.wait_for("conversation_history")

        assert harness.runtime.conversation.conversation_id == "old"

    assert event["id"] == "old"
    assert event["messages"] == [
        {"role": "user", "text": "Hola"},
        {"role": "assistant", "agent": "jarvis", "text": "Buenas"},
    ]


async def test_resume_unknown_id_publishes_no_history(tmp_path):
    home, _ = home_for(tmp_path)

    async with Harness(home) as harness:
        harness.send(type="resume_conversation", id="nope")
        [error] = await harness.wait_for("error")

    assert error["source"] == "resume_conversation"
    assert harness.of("conversation_history") == []


async def test_other_conversation_commands_publish_no_history(tmp_path):
    home, _ = home_for(tmp_path)

    async with Harness(home) as harness:
        seed(harness, "a", ("user", "uno"))
        seed(harness, "b", ("user", "dos"))
        harness.send(type="list_conversations")
        harness.send(type="new_conversation")
        harness.send(type="delete_conversation", id="b")
        await harness.wait_for("conversations", count=3)

    assert harness.of("conversation_history") == []


async def test_start_publishes_the_front_model_id_once(tmp_path):
    home, _ = home_for(tmp_path)

    async with Harness(home) as harness:
        pass

    assert [event["name"] for event in harness.of("assistant_model")] == ["claude-haiku-5-5"]


async def test_start_resolves_the_alias_with_the_configured_models(tmp_path):
    home, _ = home_for(tmp_path)
    set_config(home, "models:\n  claude-haiku: claude-opus-5-5\n  claude-sonnet: x\n")

    async with Harness(home) as harness:
        pass

    assert [event["name"] for event in harness.of("assistant_model")] == ["claude-opus-5-5"]


async def test_failed_start_publishes_no_model(tmp_path):
    home, _ = home_for(tmp_path)
    set_config(home, "front: [")
    events: list[dict] = []
    runtime = CoreRuntime(
        home, events.append, chat_engine=FakeChatEngine(), engine=FakeModelEngine([]), environ={}
    )
    serving = asyncio.create_task(runtime.serve())
    async with asyncio.timeout(5):
        while not any(event["type"] == "error" for event in events):
            await asyncio.sleep(0.01)
    runtime.submit({"type": "stop"})
    await asyncio.wait_for(serving, 5)

    assert [event["source"] for event in events if event["type"] == "error"] == ["startup"]
    assert [event for event in events if event["type"] == "assistant_model"] == []
