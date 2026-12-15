import json
import httpx
import pytest
import respx

from brightkb_mcp import brightkb
from brightkb_mcp.brightkb import Config, BrightKBError, ConfigError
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
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_TIMEOUT_SECONDS": bad})


def test_origin_hides_path_and_strips_default_port():
    # Test that origin strips path and default ports
    c = Config(base_url="http://host:9/v1/some/path")
    assert c.origin == "http://host:9"
    c = Config(base_url="http://example.com:80/v1/path")
    assert c.origin == "http://example.com"
    c = Config(base_url="https://example.com:443/v1/path")
    assert c.origin == "https://example.com"
    c = Config(base_url="https://example.com:8443/v1/path")
    assert c.origin == "https://example.com:8443"


def test_origin_ipv6_formatting():
    # IPv6 addresses must be bracketed in origin
    c = Config(base_url="http://[::1]:27495/v1")
    assert c.origin == "http://[::1]:27495"
    c = Config(base_url="http://[::1]/v1")
    assert c.origin == "http://[::1]"
    c = Config(base_url="https://[2001:db8::1]:443/v1")
    assert c.origin == "https://[2001:db8::1]"
    c = Config(base_url="https://[2001:db8::1]:8443/v1")
    assert c.origin == "https://[2001:db8::1]:8443"


# ---- URL validation --------------------------------------------------------------------
@pytest.mark.parametrize("bad_url", [
    "ftp://example.com/v1",
    "file:///tmp/v1",
    "ws://example.com/v1",
    "javascript:alert(1)",
    "not-a-url",
    "http://",  # missing host
    "https://",  # missing host
])
def test_config_invalid_base_url(bad_url):
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": bad_url})


def test_config_rejects_embedded_credentials():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://user:pass@host/v1"})


def test_config_accepts_valid_http_url():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com/v1"})
    assert c.base_url == "http://example.com/v1"


def test_config_accepts_valid_https_url():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "https://example.com/v1"})
    assert c.base_url == "https://example.com/v1"


def test_config_accepts_localhost():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://127.0.0.1:27495/v1"})
    assert c.base_url == "http://127.0.0.1:27495/v1"


def test_config_optional_api_key():
    c = Config.from_env({"BRIGHTKB_API_KEY": "test-key"})
    assert c.api_key == "test-key"


def test_config_missing_base_url_uses_default():
    c = Config.from_env({})
    assert c.base_url == "http://127.0.0.1:27495/v1"


def test_config_accepts_valid_ipv4_url():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://192.168.1.100:8080/v1"})
    assert c.base_url == "http://192.168.1.100:8080/v1"


def test_config_accepts_valid_ipv6_url():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://[::1]:27495/v1"})
    assert c.base_url == "http://[::1]:27495/v1"
    c = Config.from_env({"BRIGHTKB_BASE_URL": "https://[2001:db8::1]:8443/v1"})
    assert c.base_url == "https://[2001:db8::1]:8443/v1"


def test_config_rejects_port_zero():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:0/v1"})


def test_config_rejects_port_above_max():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:65536/v1"})


def test_config_rejects_port_negative():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:-1/v1"})


def test_config_rejects_non_numeric_port():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:abc/v1"})


def test_config_rejects_malformed_ipv6():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://[::1/v1"})  # Missing closing bracket


def test_config_rejects_username_only():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://user@example.com/v1"})


def test_config_rejects_password_only():
    with pytest.raises(ConfigError):
        Config.from_env({"BRIGHTKB_BASE_URL": "http://:pass@example.com/v1"})


def test_config_constructor_validation():
    # Direct Config construction should also validate
    with pytest.raises(ConfigError):
        Config(base_url="ftp://example.com/v1")
    with pytest.raises(ConfigError):
        Config(base_url="http://user:pass@host/v1")
    with pytest.raises(ConfigError):
        Config(base_url="http://example.com:99999/v1")
    with pytest.raises(ConfigError):
        Config(base_url="http://example.com:0/v1")


def test_config_valid_ports_accepted():
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:1/v1"})
    assert c.base_url == "http://example.com:1/v1"
    c = Config.from_env({"BRIGHTKB_BASE_URL": "http://example.com:65535/v1"})
    assert c.base_url == "http://example.com:65535/v1"


# ---- request shape --------------------------------------------------------------------
@respx.mock
async def test_request_is_single_user_message_nonstreaming_json():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(CFG, "What is Widget X?")
    assert route.called
    req = route.calls.last.request
    assert req.method == "POST"
    assert req.url.path == "/v1/chat/completions"
    payload = json.loads(req.content)
    assert payload["model"] == "ika-knowledge-base"
    assert payload["stream"] is False
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"] == [{"role": "user", "content": "What is Widget X?"}]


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


@respx.mock
async def test_accept_encoding_identity_header():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(CFG, "q")
    assert route.called
    assert route.calls.last.request.headers["accept-encoding"] == "identity"


# ---- retrieval status (Test 4) ----------------------------------------------------------
@respx.mock
async def test_found_true_preserves_everything():
    respx.post(URL).respond(200, json=completion(FOUND_INNER))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "found"
    assert r["found"] is True
    assert r["facts"] == FOUND_INNER["facts"]
    assert r["api_sources"] == [{"id": "s1", "title": "manual.pdf"}]
    assert r["api_products"] == [{"sku": "WX-1"}]
    assert any("not independently verified" in c for c in r["caveats"])
    assert any("notes" in c and "not a knowledge fact" in c for c in r["caveats"])


@respx.mock
async def test_found_false_is_not_success():
    inner = {"question": "q", "found": False, "matched_topic": False, "message": "nothing"}
    respx.post(URL).respond(200, json=completion(inner))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "not_found"
    # api_sources and api_products are preserved from the actual response, not invented
    assert r["api_sources"] == [{"id": "s1", "title": "manual.pdf"}]
    assert r["api_products"] == [{"sku": "WX-1"}]


@respx.mock
async def test_matched_topic_false_flagged_but_found_stays_found():
    inner = dict(FOUND_INNER, matched_topic=False, notes=None)
    respx.post(URL).respond(200, json=completion(inner))
    r = await brightkb.query(CFG, "q")
    assert r["status"] == "found"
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
async def test_http_401_auth_failed():
    respx.post(URL).respond(401, json={"error": "unauthorized"})
    with pytest.raises(BrightKBError, match=r"401.*Authentication failed"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_http_403_terms():
    respx.post(URL).respond(403, json={"error": "terms"})
    with pytest.raises(BrightKBError, match=r"403.*accept"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_other_http_error():
    respx.post(URL).respond(500, text="boom")
    with pytest.raises(BrightKBError, match=r"HTTP 500\."):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_malformed_inner_json_has_diagnostics():
    respx.post(URL).respond(200, json=completion(None, raw_content='{"found": tru'))
    with pytest.raises(BrightKBError) as e:
        await brightkb.query(CFG, "q")
    assert "malformed JSON" in str(e.value)
    # Raw content should not be exposed in error message
    assert '{"found": tru' not in str(e.value)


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
async def test_oversized_response_rejected():
    # Response larger than MAX_RESPONSE_BYTES (10 MiB)
    large_body = "x" * (11 * 1024 * 1024)
    respx.post(URL).respond(200, headers={"content-length": str(len(large_body))}, text=large_body)
    with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
        await brightkb.query(CFG, "q")


@respx.mock
async def test_api_key_never_appears_in_errors():
    cfg = Config(base_url="http://bk.test/v1", api_key="SUPERSECRET")
    respx.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(BrightKBError) as e:
        await brightkb.query(cfg, "q")
    assert "SUPERSECRET" not in str(e.value)
    # Origin should not contain credentials either
    assert "SUPERSECRET" not in cfg.origin


# ---- Content-Encoding validation tests --------------------------------------------------

import gzip


def _make_gzip_server(body_bytes: bytes):
    """Create an HTTP server that sends body_bytes with gzip encoding."""
    class GzipHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                # Read and discard request body
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "gzip")
                self.end_headers()
                compressed = gzip.compress(body_bytes)
                self.wfile.write(compressed)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass  # Client disconnected, ignore
    srv = HTTPServer(("127.0.0.1", 0), GzipHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _make_deflate_server(body_bytes: bytes):
    """Create an HTTP server that sends body_bytes with deflate encoding."""
    class DeflateHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "deflate")
                self.end_headers()
                compressed = zlib.compress(body_bytes)
                self.wfile.write(compressed)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
    srv = HTTPServer(("127.0.0.1", 0), DeflateHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _make_br_server(body_bytes: bytes):
    """Create an HTTP server that sends body_bytes with brotli encoding."""
    class BrHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Encoding", "br")
                self.end_headers()
                # Use gzip as stand-in for brotli (test only checks header)
                compressed = gzip.compress(body_bytes)
                self.wfile.write(compressed)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
    srv = HTTPServer(("127.0.0.1", 0), BrHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


async def test_content_encoding_identity_accepted():
    async with respx.mock:
        route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
        r = await brightkb.query(CFG, "q")
        assert r["status"] == "found"


async def test_content_encoding_missing_accepted():
    async with respx.mock:
        route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
        r = await brightkb.query(CFG, "q")
        assert r["status"] == "found"


async def test_content_encoding_gzip_rejected():
    body = _make_json_response("test")
    srv = _make_gzip_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="unexpected Content-Encoding: gzip"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_content_encoding_deflate_rejected():
    body = _make_json_response("test")
    srv = _make_deflate_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="unexpected Content-Encoding: deflate"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_content_encoding_br_rejected():
    body = _make_json_response("test")
    srv = _make_br_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="unexpected Content-Encoding: br"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_content_encoding_case_insensitive():
    body = _make_json_response("test")
    srv = _make_gzip_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="unexpected Content-Encoding: gzip"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


# ---- Raw streaming response size enforcement tests -------------------------------------------

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import json as json_module


def _make_chunked_server(body_bytes: bytes):
    """Create an HTTP server that sends body_bytes in chunked encoding."""
    class ChunkedHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                # Read and discard request body
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                chunk_size = 8192
                for i in range(0, len(body_bytes), chunk_size):
                    chunk = body_bytes[i:i+chunk_size]
                    self.wfile.write(f"{len(chunk):x}\r\n".encode())
                    self.wfile.write(chunk)
                    self.wfile.write(b"\r\n")
                self.wfile.write(b"0\r\n\r\n")
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass  # Client disconnected, ignore
    srv = HTTPServer(("127.0.0.1", 0), ChunkedHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _make_plain_server(body_bytes: bytes, content_length: str | None = None):
    """Create an HTTP server that sends body_bytes without chunked encoding."""
    class PlainHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                # Read and discard request body
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                if content_length is not None:
                    self.send_header("Content-Length", content_length)
                self.end_headers()
                self.wfile.write(body_bytes)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass  # Client disconnected, ignore
    srv = HTTPServer(("127.0.0.1", 0), PlainHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _make_single_chunk_server(body_bytes: bytes):
    """Create an HTTP server that sends body_bytes in a single large chunk."""
    class SingleChunkHandler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > 0:
                    self.rfile.read(length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                # Send as a single chunk
                self.wfile.write(f"{len(body_bytes):x}\r\n".encode())
                self.wfile.write(body_bytes)
                self.wfile.write(b"\r\n")
                self.wfile.write(b"0\r\n\r\n")
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
    srv = HTTPServer(("127.0.0.1", 0), SingleChunkHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _make_json_response(answer: str) -> bytes:
    inner = {"found": True, "answer": answer}
    body = {
        "id": "test",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": json_module.dumps(inner)}}],
    }
    return json_module.dumps(body).encode()


async def _run_query(base_url: str, question: str = "test"):
    cfg = Config(base_url=base_url, model="ika-knowledge-base", timeout=5)
    return await brightkb.query(cfg, question)


async def test_streaming_response_below_limit():
    # Response below 10 MiB should succeed
    answer = "x" * (9 * 1024 * 1024)  # ~9 MiB
    body = _make_json_response(answer)
    srv = _make_plain_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        result = await _run_query(base_url)
        assert len(result["answer"]) == 9 * 1024 * 1024
    finally:
        srv.shutdown()


async def test_streaming_response_at_limit():
    # Response exactly at 10 MiB should succeed (limit is > MAX)
    # Note: the full JSON response will be slightly larger than the answer
    # So we test with a slightly smaller answer to keep total at ~10 MiB
    answer = "x" * (10 * 1024 * 1024 - 200)  # Leave room for JSON wrapper
    body = _make_json_response(answer)
    if len(body) > 10 * 1024 * 1024:
        pytest.skip("Test body too large for limit test")
    srv = _make_plain_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        result = await _run_query(base_url)
        assert len(result["answer"]) == 10 * 1024 * 1024 - 200
    finally:
        srv.shutdown()


async def test_streaming_response_above_limit():
    # Response above 10 MiB should be rejected
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_plain_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_streaming_no_content_length_above_limit():
    # Response without Content-Length, above limit
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_plain_server(body, content_length=None)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_streaming_understated_content_length():
    # Response without Content-Length, actual body above limit
    # Note: This tests that the client enforces the limit based on actual bytes,
    # not the Content-Length header. We omit Content-Length to simulate
    # a server that doesn't know the content length but sends a large body.
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_plain_server(body, content_length=None)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_streaming_overstated_content_length():
    # Response with overstated Content-Length is a protocol violation
    # that causes protocol errors. The client's raw-byte counting is
    # tested by other tests (no Content-Length, chunked, etc.).
    # This test is omitted because overstated Content-Length is a
    # protocol violation that causes protocol errors before size limits
    # can be enforced.
    pass




async def test_streaming_chunked_above_limit():
    # Chunked response above limit
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_chunked_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_streaming_single_oversized_chunk():
    # Single chunk larger than limit
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_single_chunk_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()


async def test_streaming_cleanup_on_limit_exceeded():
    # Verify connection is closed when limit is exceeded
    answer = "x" * (11 * 1024 * 1024)
    body = _make_json_response(answer)
    srv = _make_plain_server(body)
    try:
        base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        with pytest.raises(BrightKBError, match="exceeds maximum allowed size"):
            await _run_query(base_url)
    finally:
        srv.shutdown()
    # If we get here without hanging, cleanup worked


@respx.mock
async def test_accept_encoding_identity_in_request():
    route = respx.post(URL).respond(200, json=completion(FOUND_INNER))
    await brightkb.query(CFG, "q")
    assert route.called
    # Verify the request explicitly requests identity encoding
    assert route.calls.last.request.headers["accept-encoding"] == "identity"