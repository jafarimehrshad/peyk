import sys
from pathlib import Path

import pytest

from peyk.backend import sample
from peyk.backend.base import BackendError, ErrorKind
from peyk.backend.fake import FakeBackend
from peyk.instance import InstanceLock
from peyk.paths import Paths

try:
    from mcp import Client, StdioServerParameters
except ModuleNotFoundError as error:
    if error.name != "mcp":
        raise
    pytest.skip("Install the mcp extra to run the MCP tests", allow_module_level=True)

from peyk import mcp as peyk_mcp  # noqa: E402


def local_server(*args, home):
    directory = Path(sys.executable).parent
    executable = directory / ("peyk-mcp.exe" if sys.platform == "win32" else "peyk-mcp")
    return Client(
        StdioServerParameters(
            command=str(executable),
            args=list(args),
            env={"PEYK_HOME": str(home)},
            cwd=home.parent,
        )
    )


async def test_demo_stdio(tmp_path):
    home = tmp_path / "unused-profile"
    async with local_server("--demo", home=home) as client:
        tools = (await client.list_tools()).tools
        assert {tool.name for tool in tools} == {
            "status",
            "list_chats",
            "get_chat_history",
            "search_messages",
        }
        assert all(tool.annotations.read_only_hint is True for tool in tools)
        assert all(tool.output_schema is not None for tool in tools)

        status = await client.call_tool("status", {})
        assert status.structured_content == {"mode": "demo", "session": "simulated"}

        result = await client.call_tool("list_chats", {"limit": 2})
        assert len(result.structured_content["chats"]) == 2
        assert all("chat_id" in chat for chat in result.structured_content["chats"])

        args = {"chat_id": str(sample.SARA), "limit": 2}
        history = (await client.call_tool("get_chat_history", args)).structured_content
        cursor = history["next_before_message_id"]
        assert len(history["messages"]) == 2
        assert cursor == history["messages"][0]["message_id"]
        previous = await client.call_tool("get_chat_history", {**args, "before_message_id": cursor})
        assert all(
            message["message_id"] < cursor for message in previous.structured_content["messages"]
        )

        hits = await client.call_tool(
            "search_messages", {"query": " a ", "chat_id": str(sample.SARA), "limit": 1}
        )
        assert len(hits.structured_content["matches"]) == 1
        assert hits.structured_content["matches"][0]["message"]["chat_id"] == str(sample.SARA)
        assert not hits.structured_content["has_more"]
        global_hits = await client.call_tool("search_messages", {"query": "a", "limit": 1})
        assert global_hits.structured_content["has_more"]

        for name, invalid in [
            ("get_chat_history", {"chat_id": "@somebody"}),
            ("get_chat_history", {"chat_id": str(sample.SARA), "before_message_id": -1}),
            ("search_messages", {"query": "   "}),
            ("list_chats", {"limit": 51}),
        ]:
            assert (await client.call_tool(name, invalid)).is_error
    assert not home.exists()


async def test_live_stdio_without_login(tmp_path):
    home = tmp_path / "unused-profile"
    async with local_server(home=home) as client:
        status = await client.call_tool("status", {})
        expected = "missing" if sys.platform == "win32" else "unsupported_platform"
        assert status.structured_content == {"mode": "telegram", "session": expected}
        result = await client.call_tool("list_chats", {})
        assert result.is_error
    assert not home.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Peyk's account lock uses Windows locking")
async def test_live_tools_respect_lock_and_close_after_failure(tmp_path, monkeypatch):
    paths = Paths(tmp_path / "config", tmp_path / "data")
    paths.data_dir.mkdir()
    paths.session.touch()
    backend = FakeBackend()
    backend.fail("chats", BackendError(ErrorKind.FLOOD, "sensitive detail", retry_after=12))
    monkeypatch.setattr(peyk_mcp, "_telegram_backend", lambda _: backend)

    async with Client(peyk_mcp.create_server(paths)) as client:
        lock = InstanceLock(paths.lock)
        lock.acquire()
        try:
            busy = await client.call_tool("list_chats", {})
            assert busy.is_error
            assert "Peyk is using this session" in busy.content[0].text
            assert backend.calls == []
        finally:
            lock.release()

        limited = await client.call_tool("list_chats", {})
        assert limited.is_error
        assert "12 seconds" in limited.content[0].text
        assert "sensitive detail" not in limited.content[0].text
        assert backend.closed

        chats = await client.call_tool("list_chats", {"limit": 1})
        assert len(chats.structured_content["chats"]) == 1
