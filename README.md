# brightkb-mcp

[![Tests](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

A lightweight, security-conscious stdio Model Context Protocol (MCP) server that exposes a local **BrightKB** knowledge base to MCP-compatible agents through one tool: `brightkb_query(question)`.

The server translates MCP tool calls into BrightKB Chat Completions API requests, normalises the response and preserves available source metadata. Agents do not need to handle BrightKB's HTTP request format or its JSON-inside-JSON response structure.

BrightKB is a retrieval system, not an LLM. It reads only the last user message and does not maintain conversation memory. Consequently, this server sends one self-contained user message per request and implements no memory, indexing or search of its own. The calling agent supplies context and reasons over the retrieved results.

## Features

- One MCP tool: `brightkb_query(question)`.
- Standard input/output (stdio) transport.
- BrightKB Chat Completions API integration.
- Structured response normalisation.
- Preservation of returned source metadata and citations.
- Explicit retrieval status and evidence-quality caveats.
- Configurable endpoint, model and request timeout.
- Optional API key authentication.
- HTTP response-size and content-encoding safeguards.
- Credential-free error reporting.

## Architecture

```mermaid
flowchart LR
    A["MCP Client<br/>Hermes / OpenCode / OMP"]
    B["BrightKB MCP<br/>stdio server"]
    C["BrightKB API<br/>HTTP Chat Completions"]
    D["BrightKB Knowledge Base"]

    A <-->|MCP tool call / result| B
    B -->|HTTP request| C
    C <--> D
```

The MCP server is an adapter. Retrieval is performed by BrightKB, while the calling agent remains responsible for interpreting and reasoning over the returned information.

## Project status

BrightKB MCP is an early-stage implementation, version `0.1.0`.

The core adapter, configuration handling, response safeguards, automated tests and example client configurations are implemented. Two live integration tests are optional and require a running BrightKB instance.

A successful test run against mocked responses does not establish that a live BrightKB service is available or that its retrieved information is accurate.

## Installation

Requirements:

- Python 3.11 or later.
- Access to a running BrightKB instance.
- An MCP-compatible client.

From the repository directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install .
```

To install the development and test dependencies:

```bash
.venv/bin/python -m pip install -e ".[test]"
```

Windows:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install .
```

## Dependencies

Runtime dependencies:

| Dependency | Version constraint | Purpose |
|---|---|---|
| `mcp` | `>=2.3,<3` | Official MCP Python SDK |
| `httpx` | `>=0.28,<1` | HTTP client |

Test dependencies:

| Dependency | Version constraint | Purpose |
|---|---|---|
| `pytest` | `>=8,<10` | Test framework |
| `pytest-asyncio` | `>=1.0,<2` | Asynchronous test support |
| `respx` | `>=0.22,<1` | HTTPX request mocking |

The implementation uses the MCP SDK 2.x API, including `MCPServer`.

## Configuration

All configuration variables are optional. Set them in the MCP client's environment block.

| Variable | Default | Description |
|---|---|---|
| `BRIGHTKB_BASE_URL` | `http://127.0.0.1:27495/v1` | BrightKB API base URL |
| `BRIGHTKB_MODEL` | `ika-knowledge-base` | BrightKB model identifier |
| `BRIGHTKB_TIMEOUT_SECONDS` | `30` | HTTP request timeout in seconds |
| `BRIGHTKB_API_KEY` | Unset | Optional API key |

The `.env.example` file documents the available variables. The server does not read `.env` files itself; configuration must be supplied by the MCP client or execution environment.

### Configuration rules

- `BRIGHTKB_BASE_URL` must use the `http://` or `https://` scheme.
- The URL must include a hostname.
- If a TCP port is specified, it must be between 1 and 65535.
- Credentials must not be embedded in the URL. Use `BRIGHTKB_API_KEY` instead.
- `BRIGHTKB_TIMEOUT_SECONDS` must be a positive number.

## One-time prerequisite

BrightKB returns HTTP 403 until its terms have been accepted in the BrightKB application.

Accept the terms through the BrightKB interface before using this MCP server. The server reports this condition and does not attempt to bypass it.

## Run and verify

### Check BrightKB availability

If BrightKB is running locally:

```bash
curl -fsS http://127.0.0.1:27495/v1/models
```

The command should return a successful HTTP response. A connection failure indicates that BrightKB is not reachable at the configured endpoint.

### Run the MCP server

The MCP client starts the server as a stdio process:

```bash
.venv/bin/python -m brightkb_mcp
```

Alternatively:

```bash
.venv/bin/brightkb-mcp
```

Standard output is reserved for MCP protocol communication. Application logs are written to standard error.

### Run automated tests

Install test dependencies:

```bash
.venv/bin/python -m pip install -e ".[test]"
```

Run the mocked and protocol test suite:

```bash
.venv/bin/python -m pytest -q
```

These tests do not require a running BrightKB service.

### Run live integration tests

Live integration tests require a reachable BrightKB instance and an appropriate test question:

```bash
BRIGHTKB_INTEGRATION=1 \
BRIGHTKB_TEST_QUESTION="<a question BrightKB can answer>" \
.venv/bin/python -m pytest -m integration -v -s
```

Live integration tests are separate from the normal mocked test suite. A skipped integration test has not verified live service behaviour.

## The MCP tool

The server exposes one tool:

```python
brightkb_query(question: str)
```

It returns structured content, also mirrored as JSON text for clients that do not consume structured output.

### Response fields

| Field | Meaning |
|---|---|
| `status` | `found`, `not_found` or `unknown`, derived only from BrightKB's boolean `found` value. |
| `caveats` | Plain-language warnings about retrieval and evidence limitations. |
| `question` | The question sent to BrightKB, when returned. |
| `found` | BrightKB's original retrieval indicator. |
| `matched_topic` | BrightKB's topic-match information, when returned. |
| `message` | BrightKB's response message, when returned. |
| `summary` | BrightKB's summary, when returned. |
| `answer` | BrightKB's answer, when returned. |
| `facts` | Facts returned by BrightKB, including their original citations. |
| `products` | Products in BrightKB's inner JSON response, when returned. |
| `concept_map_url` | Concept map URL, when returned. |
| `notes` | User-authored standing instructions, not independently established knowledge. |
| `other_fields` | Additional fields from BrightKB's inner JSON, preserved as-is. |
| `api_sources` | Top-level API `sources`, when returned. |
| `api_products` | Top-level API `products`, when returned. |

Top-level `api_products` is kept separate from inner-JSON `products` to avoid ambiguity.

### Retrieval status and evidence quality

The `status` field reflects BrightKB's retrieval indicator. It does not independently assess the accuracy or relevance of the retrieved information.

The following distinctions are important:

- **Retrieved:** BrightKB returned information.
- **Supported:** An identifiable source provides relevant support for a statement.
- **Verified:** A claim has been independently checked against an appropriate source.

A successful retrieval does not establish that the answer is accurate, current, relevant or independently verified.

The response includes caveats where appropriate:

- `found=false` means BrightKB did not indicate a successful retrieval.
- A false or empty `matched_topic` does not establish an exact topic match.
- `notes` are user-authored standing instructions, not knowledge-base evidence.
- Citations are preserved as returned; the MCP server does not independently validate them.

## Error handling

Failures are returned as MCP tool errors (`isError: true`) with short, credential-free messages.

Supported error categories include:

- Connection refused.
- Request timeout.
- HTTP 401: authentication failure.
- HTTP 403: BrightKB terms not accepted.
- Other HTTP errors: status code only, without response-body disclosure.
- Non-JSON response.
- Unexpected completion structure.
- Malformed inner JSON, without exposing raw content.
- Oversized response.
- Unexpected content encoding.

The server does not expose API credentials or raw error response bodies in its error messages.

## Response size and compression safeguards

The server enforces a maximum response size of **10 MiB** on the raw HTTP response body.

Compression is explicitly disabled:

- Requests send `Accept-Encoding: identity`.
- Responses with `Content-Encoding: identity` or no content-encoding header are accepted.
- Responses using `gzip`, `deflate`, `br` or another content encoding are rejected.

The response-size limit is enforced while streaming raw response bytes, before the response body is fully buffered.

The 10 MiB limit applies to raw response bytes. JSON parsing and Python object allocation require additional memory, so this is not a guarantee of a strict 10 MiB peak process-memory limit.

## Connect your agents

The examples in `examples/` are configuration snippets to merge into existing client configurations. They are not intended to replace complete configuration files.

Back up existing configurations first. Replace `/ABSOLUTE/PATH/TO` with the absolute path to this repository.

### Hermes Agent

Example: `examples/hermes-config.yaml`

Merge the `mcp_servers` entry into:

```text
~/.hermes/config.yaml
```

Hermes passes a stdio server the environment variables listed in its configuration, along with its safe baseline. Keep the required `BRIGHTKB_*` variables in the server's environment block.

### OpenCode

Example: `examples/opencode.json`

Merge the `mcp` entry into the relevant OpenCode configuration file.

Useful commands for checking the configured server include:

```bash
opencode mcp list
opencode mcp debug <name>
```

### OMP (oh-my-pi)

Upstream OMP documentation describes MCP support through `mcpServers` in:

```text
~/.omp/agent/mcp.json
```

or:

```text
.omp/mcp.json
```

This configuration has not been verified against every installed OMP version. No OMP configuration example is shipped. Check the documentation and `/mcp` command for the installed version before configuring the server.

## Security considerations

- The server uses a local BrightKB endpoint by default.
- HTTPS is supported through the configured base URL.
- Credentials must be supplied separately from the endpoint URL.
- HTTP errors do not expose response bodies.
- The server enforces a raw response-size limit.
- Compressed HTTP responses are rejected.
- The server does not bypass BrightKB's terms acceptance requirement.
- The server does not independently verify retrieved facts or source authenticity.

Users should ensure that their BrightKB endpoint and MCP client environment are appropriately secured.

## Troubleshooting

| Symptom | Possible cause | Action |
|---|---|---|
| Connection refused | BrightKB is not running or is unreachable | Check the BrightKB service and `BRIGHTKB_BASE_URL`. |
| HTTP 403 | BrightKB terms have not been accepted | Accept the terms in the BrightKB application. |
| HTTP 401 | Authentication failure | Check `BRIGHTKB_API_KEY` and the service's authentication configuration. |
| Request timeout | BrightKB is slow or unreachable | Check service availability and adjust `BRIGHTKB_TIMEOUT_SECONDS` if appropriate. |
| MCP server does not start | Invalid configuration or missing dependencies | Check the environment and install the project dependencies. |
| MCP protocol errors | Non-protocol output written to stdout | Ensure application logs are written to stderr. |
| Response rejected | Response exceeds the size limit or uses unsupported encoding | Check the BrightKB API response configuration. |

## Project scope

BrightKB MCP is deliberately limited to acting as an adapter between an MCP client and the BrightKB API.

The following capabilities are outside its scope:

- Conversation memory.
- Session state.
- Knowledge-base indexing.
- Vector search.
- Additional databases.
- Web search.
- Agent orchestration.
- API gateways.
- User interfaces.

These responsibilities belong to BrightKB or the calling agent, not this MCP adapter.

## Repository structure

```text
brightkb-mcp/
├── .github/
│   └── workflows/
│       └── tests.yml
├── docs/
│   ├── architecture.md
│   ├── evidence-quality.md
│   └── troubleshooting.md
├── examples/
│   ├── hermes-config.yaml
│   └── opencode.json
├── src/
│   └── brightkb_mcp/
│       ├── __init__.py
│       ├── __main__.py
│       ├── brightkb.py
│       └── server.py
├── tests/
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
├── pyproject.toml
├── README.md
└── SECURITY.md
```

## Licence

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for the full licence text.

Copyright (c) 2026 Perspicacious Solutions Pty Ltd.

The MIT License permits use, copying, modification, distribution, sublicensing and sale, subject to the conditions in the licence. It is provided without warranty.
