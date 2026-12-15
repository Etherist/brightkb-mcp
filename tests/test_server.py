"""MCP-level tests: tool discovery and calls over a real stdio subprocess."""

import sys

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from conftest import FOUND_INNER, completion


def params(base_url, **extra_env):
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "brightkb_mcp"],
        env={"BRIGHTKB_BASE_URL": base_url, "BRIGHTKB_TIMEOUT_SECONDS": "5", **extra_env},
    )


async def test_discovery_and_found_call(fake_brightkb):
    async with Client(params(fake_brightkb.base_url)) as client:
        tools = (await client.list_tools()).tools
        assert [t.name for t in tools] == ["brightkb_query"]
        schema = tools[0].input_schema
        assert schema["required"] == ["question"]

        res = await client.call_tool("brightkb_query", {"question": "What is Widget X?"})
        assert not res.is_error
        data = res.structured_content
        assert data["status"] == "found"
        assert data["facts"] == FOUND_INNER["facts"]
        assert data["api_sources"] == [{"id": "s1", "title": "manual.pdf"}]

    sent = fake_brightkb.requests[-1]["body"]
    assert sent["messages"] == [{"role": "user", "content": "What is Widget X?"}]
    assert sent["model"] == "ika-knowledge-base" and sent["stream"] is False
    assert fake_brightkb.requests[-1]["auth"] is None


async def test_api_key_sent_as_bearer(fake_brightkb):
    async with Client(params(fake_brightkb.base_url, BRIGHTKB_API_KEY="tok")) as client:
        await client.call_tool("brightkb_query", {"question": "q"})
    assert fake_brightkb.requests[-1]["auth"] == "Bearer tok"


async def test_not_found_is_not_reported_as_success(fake_brightkb):
    fake_brightkb.responder = lambda r: (200, completion({"found": False, "matched_topic": False}))
    async with Client(params(fake_brightkb.base_url)) as client:
        res = await client.call_tool("brightkb_query", {"question": "q"})
    assert res.structured_content["status"] == "not_found"


async def test_403_is_tool_error(fake_brightkb):
    fake_brightkb.responder = lambda r: (403, {"error": "terms"})
    async with Client(params(fake_brightkb.base_url)) as client:
        res = await client.call_tool("brightkb_query", {"question": "q"})
    assert res.is_error and "403" in res.content[0].text and "terms" in res.content[0].text


async def test_malformed_response_is_tool_error(fake_brightkb):
    fake_brightkb.responder = lambda r: (200, completion(None, raw_content="not json"))
    async with Client(params(fake_brightkb.base_url)) as client:
        res = await client.call_tool("brightkb_query", {"question": "q"})
    assert res.is_error and "malformed JSON" in res.content[0].text


async def test_service_unavailable_is_tool_error():
    # port 1 on localhost: connection refused
    async with Client(params("http://127.0.0.1:1/v1")) as client:
        res = await client.call_tool("brightkb_query", {"question": "q"})
    assert res.is_error and "Cannot connect to BrightKB" in res.content[0].text


async def test_empty_question_is_tool_error(fake_brightkb):
    async with Client(params(fake_brightkb.base_url)) as client:
        res = await client.call_tool("brightkb_query", {"question": "   "})
    assert res.is_error and "non-empty" in res.content[0].text
    assert fake_brightkb.requests == []


def test_bad_config_exits_cleanly_on_stderr():
    import subprocess

    p = subprocess.run([sys.executable, "-m", "brightkb_mcp"], capture_output=True, text=True,
                       env={"BRIGHTKB_TIMEOUT_SECONDS": "oops", "PATH": ""}, timeout=20)
    assert p.returncode == 2 and p.stdout == "" and "BRIGHTKB_TIMEOUT_SECONDS" in p.stderr
