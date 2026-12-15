"""Real-BrightKB tests. Skipped unless BRIGHTKB_INTEGRATION=1.

  BRIGHTKB_INTEGRATION=1 BRIGHTKB_TEST_QUESTION="<a question you know BrightKB answers>" \
      pytest -m integration -v

BRIGHTKB_TEST_QUESTION is deliberately not defaulted: the knowledge base's contents are yours.
"""

import os
import sys

import httpx
import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from brightkb_mcp.brightkb import Config

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("BRIGHTKB_INTEGRATION") != "1",
                       reason="set BRIGHTKB_INTEGRATION=1 to run against a real BrightKB"),
]
CFG = Config.from_env()
QUESTION = os.environ.get("BRIGHTKB_TEST_QUESTION")


def test_models_endpoint_lists_expected_model():
    headers = {"Authorization": f"Bearer {CFG.api_key}"} if CFG.api_key else {}
    r = httpx.get(f"{CFG.base_url}/models", headers=headers, timeout=CFG.timeout)
    assert r.status_code == 200
    assert CFG.model in [m["id"] for m in r.json()["data"]]


@pytest.mark.skipif(not QUESTION, reason="set BRIGHTKB_TEST_QUESTION")
async def test_mcp_roundtrip_against_real_brightkb():
    p = StdioServerParameters(command=sys.executable, args=["-m", "brightkb_mcp"],
                              env={k: v for k, v in os.environ.items() if k.startswith("BRIGHTKB_")})
    async with Client(p) as client:
        assert "brightkb_query" in [t.name for t in (await client.list_tools()).tools]
        res = await client.call_tool("brightkb_query", {"question": QUESTION})
        print(res.structured_content)
        assert not res.is_error, res.content[0].text
        assert res.structured_content["status"] in {"found", "not_found", "unknown"}
