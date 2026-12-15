# brightkb-mcp

[![Tests](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

A small stdio MCP server that exposes a local **BrightKB** knowledge base to MCP-capable agents
through one tool: `brightkb_query(question)`. Agents never see BrightKB's HTTP request shape or its
JSON-inside-JSON response format.

BrightKB is a retrieval system, not an LLM. It reads only the last user message and keeps no
memory, so this server sends exactly one self-contained user message per call and implements no
memory, indexing or search of its own. The calling agent supplies context and reasons over results.

## Install

Python 3.11+. From this directory:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .            # add ".[test]" for the test suite
```

Windows: use `.venv\Scripts\pip` / `.venv\Scripts\python.exe`.

Dependencies: `mcp>=2.3,<3` (official SDK; 2.x renamed `FastMCP` to `MCPServer`, which this code
uses) and `httpx>=0.28,<1`.

## Configuration (all optional; set in your MCP client's env block)

| Variable | Default |
|---|---|
| `BRIGHTKB_BASE_URL` | `http://127.0.0.1:27495/v1` |
| `BRIGHTKB_MODEL` | `ika-knowledge-base` |
| `BRIGHTKB_TIMEOUT_SECONDS` | `30` |
| `BRIGHTKB_API_KEY` | unset (no `Authorization` header is sent) |

`.env.example` documents these; the server does not read `.env` files itself.

### Configuration rules

- `BRIGHTKB_BASE_URL` must use `http://` or `https://` scheme (no `ftp`, `file`, etc.).
- `BRIGHTKB_BASE_URL` must include a host (e.g. `http://localhost:27495/v1`).
- `BRIGHTKB_BASE_URL` must specify a valid TCP port (1–65535) if a port is given.
- Credentials must not be embedded in `BRIGHTKB_BASE_URL`; use `BRIGHTKB_API_KEY` instead.
- `BRIGHTKB_TIMEOUT_SECONDS` must be a positive number (seconds).
## One-time prerequisite

BrightKB returns HTTP 403 until its terms are accepted **in the BrightKB application**. This server
reports that clearly and does not try to bypass it.

## Run / verify

```bash
# Real service, if running (Test 1 and 2 against live BrightKB):
curl -s http://127.0.0.1:27495/v1/models
BRIGHTKB_INTEGRATION=1 BRIGHTKB_TEST_QUESTION="<a question BrightKB can answer>" \
  .venv/bin/python -m pytest -m integration -v -s

# Mocked + protocol tests (no BrightKB needed):
.venv/bin/pip install -e ".[test]" && .venv/bin/python -m pytest
```

The server itself is started by the agent: `.venv/bin/python -m brightkb_mcp` (or `.venv/bin/brightkb-mcp`).
stdout is reserved for MCP; all logs go to stderr.

## The tool

`brightkb_query(question: str)` returns structured content (also mirrored as JSON text for clients
that ignore structured output):

| Key | Meaning |
|---|---|
| `status` | `found` / `not_found` / `unknown`, derived only from BrightKB's boolean `found`. `not_found` is **not** a successful retrieval. |
| `caveats` | Plain-language warnings: nothing is independently verified; `found=false`; `matched_topic` false/empty means no exact topic match; `notes` are user-authored standing instructions, not knowledge. |
| `question`, `found`, `matched_topic`, `message`, `summary`, `answer`, `facts`, `products`, `concept_map_url`, `notes` | Copied unchanged from BrightKB's inner JSON when present. `facts` keep their own citations untouched. |
| `other_fields` | Any further inner-JSON fields BrightKB sent, preserved as-is. |
| `api_sources`, `api_products` | The response's **top-level** `sources` / `products` (named apart because the inner JSON also has `products`). Omitted if not returned. |

Failures are returned as MCP tool errors (`isError: true`) with a short, credential-free message:
connection refused, timeout, HTTP 401 (authentication failed), HTTP 403 (terms not accepted),
other HTTP errors (status only, no response body), non-JSON body, unexpected completion structure,
malformed inner JSON (without raw content), oversized response, unexpected content encoding,
## Response size and compression

The server enforces a hard limit of **10 MiB** on the raw HTTP response body.

Compression is explicitly disabled:
- The request sends `Accept-Encoding: identity`.
- Only responses with `Content-Encoding: identity` or no `Content-Encoding` header are accepted.
- Responses with `Content-Encoding: gzip`, `deflate`, `br`, or any other encoding are rejected.

The 10 MiB limit applies to the **raw response bytes received**, before any decompression would occur. This prevents decompression bombs and bounds peak memory usage during streaming.

Note: JSON parsing and Python object allocation will require additional memory beyond the 10 MiB response buffer. The server does not claim a strict 10 MiB peak-process-memory guarantee.


## Connect your agents

Both examples are **snippets to merge**, not files to drop in. Back up first and keep your existing
servers. Replace `/ABSOLUTE/PATH/TO` with this directory.

- **Hermes Agent**: `examples/hermes-config.yaml` -> `mcp_servers` in `~/.hermes/config.yaml`.
  Hermes passes a stdio server only the `env` you list (plus a safe baseline), so keep `BRIGHTKB_*` there.
- **OpenCode**: `examples/opencode.json` -> `mcp` in your `opencode.json`
  (`opencode mcp list` / `opencode mcp debug <name>` are in its docs for checking).
- **OMP (oh-my-pi)**: its upstream docs describe MCP support via `mcpServers` in
  `~/.omp/agent/mcp.json` (or `.omp/mcp.json`), but this was **not verified against your installed
  version**, so no config is shipped. Check your version's `/mcp` command and docs first.

## Licence

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for the
full licence text.

Copyright (c) 2026 Perspicacious Solutions Pty Ltd.

The MIT License permits use, copying, modification, distribution, sublicensing and sale,
subject to the conditions in the licence. It is provided without warranty.

## Scope

Deliberately out of scope: conversation memory, session state, indexing, vector search, extra
databases, web search, orchestration, gateways, UI.
