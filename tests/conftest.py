import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

FOUND_INNER = {
    "question": "What is Widget X?",
    "found": True,
    "matched_topic": "Widget X",
    "message": "ok",
    "summary": "Widget X is a thing.",
    "answer": "Widget X does a thing.",
    "facts": [
        {"fact": "Widget X weighs 2kg.", "citations": [{"source": "manual.pdf", "page": 4}]},
        {"fact": "Widget X is blue.", "citations": []},
    ],
    "products": [{"name": "Widget X"}],
    "concept_map_url": "http://127.0.0.1:27495/maps/widget-x",
    "notes": "Always answer in British English.",
    "future_field": {"keep": "me"},
}
TOP_SOURCES = [{"id": "s1", "title": "manual.pdf"}]
TOP_PRODUCTS = [{"sku": "WX-1"}]


def completion(inner, *, sources=TOP_SOURCES, products=TOP_PRODUCTS, raw_content=None):
    body = {
        "id": "x",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": raw_content if raw_content is not None else json.dumps(inner),
                },
            }
        ],
    }
    if sources is not None:
        body["sources"] = sources
    if products is not None:
        body["products"] = products
    return body


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"data": [{"id": "ika-knowledge-base"}]})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length))
        self.server.requests.append({"body": req, "auth": self.headers.get("Authorization")})
        code, payload = self.server.responder(req)
        self._send(code, payload)


@pytest.fixture
def fake_brightkb():
    """A real local HTTP server standing in for BrightKB. Set .responder to change behaviour."""
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    srv.requests = []
    srv.responder = lambda req: (200, completion(FOUND_INNER))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    srv.base_url = f"http://127.0.0.1:{srv.server_address[1]}/v1"
    yield srv
    srv.shutdown()
