import json

import httpx
import pytest
import respx

from brightkb_mcp import brightkb
from brightkb_mcp.brightkb import BrightKBError, Config

from conftest import FOUND_INNER, TOP_PRODUCTS, TOP_SOURCES, completion

CFG = Config(base_url="http://bk.test/v1", model="ika-knowledge-base", timeout=5)
URL = "http://bk.test/v1/chat/completions"


# ---- configuration --------------------------------------------------------------------
def test_config_defaults():
    c = Config.from_env({})
    assert (c.base_url, c.model, c.timeout, c.api_key) == (
        "http://127.0.0.1:27495/v1", "ika-knowledge-base", 30.0, "")


def test_config_overrides_and_trailing_slash():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://h:1/v1/", "BRIGHTKB_MODEL": "m",
                         "BRIGHTKB_TIMEOUT_SECONDS": "7.5", "BRIGHTKB_API_KEY": " k "})
    assert (c.base_url, c.model, c.timeout, c.api_key) == ("http://h:1/v1", "m", 7.5, "k")


@pytest.mark.parametrize("bad", ["abc", "0", "-3"])
def test_config_bad_timeout(bad):
    with pytest.raises(ValueError):
        Config.from_env({"BRIGHTKB_TIMEOUT_SECONDS": bad})


def test_origin_hides_credentials_and_path():
    c = Config(base_url="http://user:secret@host:9/v1")
    assert c.origin == "http://host:9"


# ---- request shape --------------------------------------------------------------------
@respx.mock
async def test_request_is_single_user_message_nonstreaming_json():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(CFG, "  What is Widget X?  ")
    req = route.calls.last.request
    assert json.loads(req.content) == {
        "model": "ika-knowledge-base",
        "messages": [{"role": "user", "content": "What is Widget X?"}],
        "stream": False,
        "response_format": {"type": "json_object"},
    }


@respx.mock
async def test_no_auth_header_without_key():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(CFG, "q")
    assert "authorization" not in route.calls.last.request.headers


@respx.mock
async def test_auth_header_with_key():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(Config(base_url="http://bk.test/v1", api_key="tok"), "q")
    assert route.calls.last.request.headers["authorization"] == "Bearer tok"


@pytest.mark.parametrize("q", ["", "   ", "\n\t"])
async def test_empty_question_rejected_without_http(q):
    with pytest.raises(BrightKBError, match="non-empty"):
        await brightkb.query(CFG, q)


# ---- retrieval status (Test 4) ----------------------------------------------------------
@respx.mock
async def test_found_true_preserves_everything():
    respx.post(URL).respond(200, json=completion(FOUND_INNER))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "found"
    for k in brightkb.KNOWN_FIELDS:
        assert r[k] == FOUND_INNER[k], k
    # facts keep their original citations, untouched
    assert r["facts"][0]["citations"] == [{"source": "manual.pdf", "page": 4}]
    assert r["other_fields"] == {"future_field": {"keep": "me"}}
    assert r["api_sources"] == TOP_SOURCES and r["api_products"] == TOP_PRODUCTS
    assert any("has not\n" not in c and "independently verified" in c for c in r["caveats"])
    assert any("notes" in c and "not a knowledge fact" in c for c in r["caveats"])


@respx.mock
async def test_found_false_is_not_success():
    inner = {"question": "q", "found": False, "matched_topic": False, "message": "nothing"}
    respx.post(URL).respond(200, json=completion(inner, sources=None, products=None))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "not_found" and r["found"] is False
    assert any("found=false" in c for c in r["caveats"])
    assert "api_sources" not in r and "api_products" not in r  # nothing invented


@respx.mock
async def test_matched_topic_false_flagged_but_found_stays_found():
    inner = dict(FOUND_INNER, matched_topic=False, notes=None)
    respx.post(URL).respond(200, json=completion(inner))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "found" and r["matched_topic"] is False
    assert any("matched_topic" in c and "exact topic" in c for c in r["caveats"])


@respx.mock
async def test_matched_topic_true_string_has_no_warning():
    respx.post(URL).respond(200, json=completion(dict(FOUND_INNER, notes=None)))
    r = await brightkb.query(CFG, "q")
    assert not any("matched_topic" in c for c in r["caveats"])


@respx.mock
async def test_missing_found_is_unknown():
    respx.post(URL).respond(200, json=completion({"answer": "hm"}))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "unknown" and "found" not in r and r["answer"] == "hm"


# ---- errors (Test 5 and friends) --------------------------------------------------------
@respx.mock
async def test_connection_refused():
    respx.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(BrightKBError, match="Cannot connect to BrightKB at http://bk.test"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_timeout():
    respx.post(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(BrightKBError, match="did not respond within 5s"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_http_403_terms():
    respx.post(URL).respond(403, json={"error": "terms"})
    with pytest.raises(BrightKBError, match=r"403.*accept"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_other_http_error():
    respx.post(URL).respond(500, text="boom")
    with pytest.raises(BrightKBError, match=r"HTTP 500.*boom"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_malformed_inner_json_has_diagnostics():
    respx.post(URL).respond(200, json=completion(None, raw_content='{"found": tru'))
    with pytest.raises(BrightKBError) as e:
        await brightkb.query(CFG, "q")
    assert "malformed JSON" in str(e.value) and '{"found": tru' in str(e.value)


@respx.mock
async def test_inner_json_not_object():
    respx.post(URL).respond(200, json=completion(None, raw_content="[1,2]"))
    with pytest.raises(BrightKBError, match="expected an object"):
        await brightkb.query(CFG, "q")


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [{}]},
                                  {"choices": [{"message": {"content": None}}]},
                                  {"error": {"message": "nope"}}])
@respx.mock
async def test_unexpected_structure(body):
    respx.post(URL).respond(200, json=body)
    with pytest.raises(BrightKBError, match="Unexpected Chat Completions"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_non_json_http_body():
    respx.post(URL).respond(200, text="<html>hi</html>")
    with pytest.raises(BrightKBError, match="non-JSON"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_api_key_never_appears_in_errors():
    cfg = Config(base_url="http://bk.test/v1", api_key="SUPERSECRET")
    for effect in (httpx.ConnectError("x"), httpx.ReadTimeout("x")):
        respx.post(URL).mock(side_effect=effect)
        with pytest.raises(BrightKBError) as e:
            await brightkb.query(cfg, "q")
        assert "SUPERSECRET" not in str(e.value)
    respx.post(URL).respond(500, text="err")
    with pytest.raises(BrightKBError) as e:
        await brightkb.query(cfg, "q")
    assert "SUPERSECRET" not in str(e.value)
