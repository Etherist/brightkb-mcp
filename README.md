# brightkb-mcp

A small stdio Model Context Protocol (MCP) server that exposes a local **BrightKB** knowledge base to MCP-capable agents through one tool: `brightkb_query(question)`.

Agents do not need to know BrightKB's HTTP request format or its JSON-inside-JSON response format.

BrightKB is a retrieval system, not an LLM. It reads only the last user message and keeps no conversation memory. This server sends one self-contained question per call. It does not implement memory, indexing, vector search, web search or agent orchestration. The calling agent supplies context and reasons over the returned material.

[![Tests](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Etherist/brightkb-mcp/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

## Architecture

```mermaid
flowchart LR
    A["MCP Client<br/>Hermes / OpenCode / OMP"]
    B["BrightKB MCP<br/>stdio server"]
    C["BrightKB API<br/>HTTP Chat Completions"]
    D["BrightKB Knowledge Base"]

    A <-->|"MCP tool call / result"| B
    B -->|"HTTP request"| C
    C <--> D
```

The MCP server is an adapter. BrightKB performs retrieval; the calling agent remains responsible for interpreting and reasoning over the returned information.

## Contents

- [Architecture](#architecture)
- [Requirements](#requirements)
- [Install on Linux](#install-on-linux)
- [Install on Windows](#install-on-windows)
- [Configuration](#configuration)
- [BrightKB prerequisite](#brightkb-prerequisite)
- [Run and verify](#run-and-verify)
- [Connect an MCP client](#connect-an-mcp-client)
- [Tool response](#tool-response)
- [Evidence quality](#evidence-quality)
- [Response size and compression](#response-size-and-compression)
- [Troubleshooting](#troubleshooting)
- [Project scope](#project-scope)
- [Development and tests](#development-and-tests)
- [Licence](#licence)

## Requirements

- Python 3.11 or later.
- A running BrightKB service reachable over HTTP or HTTPS.
- An MCP-compatible client that supports local stdio servers.
- Git, if installing by cloning the repository.

Dependencies: `mcp>=2.3,<3` and `httpx>=0.28,<1`. The project uses the official MCP Python SDK and its `MCPServer` API.

## Install on Linux

The following instructions suit Ubuntu, Kubuntu and other common Linux distributions with Python 3.11+.

On Debian or Ubuntu-based systems, install prerequisites if needed:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip
```

Clone the repository and install it into an isolated virtual environment:

```bash
mkdir -p ~/Projects
cd ~/Projects
git clone https://github.com/Etherist/brightkb-mcp.git
cd brightkb-mcp

python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
```

Install test dependencies if you intend to run the test suite:

```bash
.venv/bin/python -m pip install -e ".[test]"
```

Manual server start:

```bash
.venv/bin/python -m brightkb_mcp
```

Normally, the MCP client starts and manages the server process. Do not run a separate manual instance for the same client configuration unless required for diagnosis.

## Install on Windows

These instructions use Windows 10/11 and PowerShell.

### 1. Install Python and Git

Install Python 3.11 or later and Git for Windows. Ensure the Python Launcher (`py`) is available. Check:

```powershell
py --version
git --version
```

### 2. Clone the repository

```powershell
New-Item -ItemType Directory -Force "$HOME\Projects" | Out-Null
Set-Location "$HOME\Projects"

git clone https://github.com/Etherist/brightkb-mcp.git
Set-Location .\brightkb-mcp
```

### 3. Create the virtual environment and install

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
```

Install test dependencies if required:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

PowerShell activation is not required. Calling the virtual environment's Python executable directly avoids changing the machine's PowerShell execution policy.

Manual server start:

```powershell
.\.venv\Scripts\python.exe -m brightkb_mcp
```

Normally, the MCP client starts and manages the server process.

## Configuration

All variables are optional. Set them in the MCP client's environment block, or export them in the shell before starting the server.

| Variable | Default | Purpose |
|---|---|---|
| `BRIGHTKB_BASE_URL` | `http://127.0.0.1:27495/v1` | BrightKB API base URL |
| `BRIGHTKB_MODEL` | `ika-knowledge-base` | Model identifier sent to BrightKB |
| `BRIGHTKB_TIMEOUT_SECONDS` | `30` | HTTP request timeout in seconds |
| `BRIGHTKB_API_KEY` | Unset | Optional bearer token; when unset, no Authorization header is sent |

`.env.example` documents the variables for reference. The server does **not** load `.env` files itself. Configure values in the MCP client's `env` or `environment` block, or export them in the process environment.

Configuration validation:

- `BRIGHTKB_BASE_URL` must use `http://` or `https://` and include a host.
- If a port is specified, it must be a valid TCP port from 1 to 65535.
- Do not embed credentials in the URL. Use `BRIGHTKB_API_KEY` instead.
- `BRIGHTKB_TIMEOUT_SECONDS` must be a positive number.

Only set `BRIGHTKB_API_KEY` if your BrightKB setup requires an Authorization bearer header.

## BrightKB prerequisite

BrightKB returns HTTP 403 until its terms have been accepted in the BrightKB application. Complete that one-time acceptance in the application before using this MCP server. The MCP server reports the 403 condition; it does not attempt to bypass the prerequisite.

## Run and verify

Check that BrightKB is reachable and exposes the expected model.

Linux:

```bash
curl -sS http://127.0.0.1:27495/v1/models
```

Windows PowerShell:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:27495/v1/models"
```

The expected model identifier is `ika-knowledge-base`, unless `BRIGHTKB_MODEL` has been changed.

Run the automated tests from the repository directory.

Linux:

```bash
.venv/bin/python -m pytest -q
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

These tests use mocked HTTP responses and protocol-level checks. They do not require a running BrightKB instance.

Live integration tests are opt-in and require a reachable BrightKB service plus a question the knowledge base is expected to answer.

Linux:

```bash
BRIGHTKB_INTEGRATION=1 \
BRIGHTKB_TEST_QUESTION="A question you know BrightKB can answer" \
.venv/bin/python -m pytest -m integration -v -s
```

Windows PowerShell:

```powershell
$env:BRIGHTKB_INTEGRATION = "1"
$env:BRIGHTKB_TEST_QUESTION = "A question you know BrightKB can answer"
.\.venv\Scripts\python.exe -m pytest -m integration -v -s
```

The live round-trip test is skipped unless `BRIGHTKB_INTEGRATION=1` and `BRIGHTKB_TEST_QUESTION` are set. The question is not defaulted because each BrightKB knowledge base contains user-specific material.

## Connect an MCP client

The examples below show executable paths for each operating system. Use the absolute path to the repository on the machine running the MCP client.

The files in [`examples/`](examples/) are snippets to merge into existing configuration. Back up the existing file first. Do not replace it or remove other MCP server entries.

### Hermes Agent

Add the `brightkb` entry under the existing `mcp_servers:` key.

Typical locations:

- Linux: `~/.hermes/config.yaml`
- Windows: `%USERPROFILE%\.hermes\config.yaml`

Linux example:

```yaml
mcp_servers:
  brightkb:
    command: "/home/USER/Projects/brightkb-mcp/.venv/bin/python"
    args: ["-m", "brightkb_mcp"]
    env:
      BRIGHTKB_BASE_URL: "http://127.0.0.1:27495/v1"
      BRIGHTKB_MODEL: "ika-knowledge-base"
      BRIGHTKB_TIMEOUT_SECONDS: "30"
```

Windows example:

```yaml
mcp_servers:
  brightkb:
    command: 'C:\Users\USER\Projects\brightkb-mcp\.venv\Scripts\python.exe'
    args: ["-m", "brightkb_mcp"]
    env:
      BRIGHTKB_BASE_URL: "http://127.0.0.1:27495/v1"
      BRIGHTKB_MODEL: "ika-knowledge-base"
      BRIGHTKB_TIMEOUT_SECONDS: "30"
```

Replace `USER` and the paths with the actual account name and repository location. Hermes passes a stdio server the environment variables explicitly listed in its `env` block, together with its safe baseline environment. Keep the `BRIGHTKB_*` settings in that block. Add `BRIGHTKB_API_KEY` only if required.

### OpenCode

Merge the `brightkb` object into the existing `mcp` object. Preserve other MCP entries and settings.

Linux example:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "brightkb": {
      "type": "local",
      "command": [
        "/home/USER/Projects/brightkb-mcp/.venv/bin/python",
        "-m",
        "brightkb_mcp"
      ],
      "enabled": true,
      "environment": {
        "BRIGHTKB_BASE_URL": "http://127.0.0.1:27495/v1",
        "BRIGHTKB_MODEL": "ika-knowledge-base",
        "BRIGHTKB_TIMEOUT_SECONDS": "30"
      }
    }
  }
}
```

Windows example:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "brightkb": {
      "type": "local",
      "command": [
        "C:\\Users\\USER\\Projects\\brightkb-mcp\\.venv\\Scripts\\python.exe",
        "-m",
        "brightkb_mcp"
      ],
      "enabled": true,
      "environment": {
        "BRIGHTKB_BASE_URL": "http://127.0.0.1:27495/v1",
        "BRIGHTKB_MODEL": "ika-knowledge-base",
        "BRIGHTKB_TIMEOUT_SECONDS": "30"
      }
    }
  }
}
```

Replace `USER` and the path with the actual repository location. If the MCP client runs on a different machine from BrightKB, `127.0.0.1` refers to the client machine; use the reachable BrightKB host instead.

Check the OpenCode MCP configuration with:

```text
opencode mcp list
opencode mcp debug brightkb
```

### OMP (oh-my-pi)

Upstream OMP documentation describes MCP configuration through `mcpServers` in `~/.omp/agent/mcp.json` or `.omp/mcp.json`. This project's OMP configuration has **not been verified against a specific installed OMP version**. No OMP configuration is supplied. Check the documentation and `/mcp` command for the installed version before configuring it.

## Tool response

The server exposes one read-only MCP tool:

```text
brightkb_query(question: str)
```

The question should be focused and self-contained. Include the subject explicitly; do not rely on pronouns such as "it" or references such as "as above". Narrow questions generally produce more useful retrieval results.

The tool returns structured content and also mirrors it as JSON text for clients that do not consume structured output.

| Field | Meaning |
|---|---|
| `status` | `found`, `not_found` or `unknown`, derived only from BrightKB's boolean `found` value. |
| `caveats` | Warnings about retrieval and interpretation, including the absence of independent verification. |
| `question`, `found`, `matched_topic`, `message`, `summary`, `answer`, `facts`, `products`, `concept_map_url`, `notes` | Fields copied from BrightKB's inner JSON when present. Citations within `facts` are preserved. |
| `other_fields` | Additional fields in BrightKB's inner JSON, preserved without discarding them. |
| `api_sources`, `api_products` | Top-level API `sources` and `products`, kept separate from similarly named inner fields. |

Failures are returned as MCP tool errors with short, credential-free messages. Error categories include connection failure, timeout, HTTP errors, non-JSON responses, unexpected response structures, malformed inner JSON, oversized responses and unsupported content encodings.

## Evidence quality

A successful API response means BrightKB returned a response. It does not establish that the retrieved material is relevant, accurate, current or authoritative.

- **Retrieved**: BrightKB returned the material.
- **Supported**: an identifiable source in the returned material provides relevant support.
- **Verified**: the claim has been independently checked against an appropriate source.

The MCP server preserves BrightKB's citations and metadata. It does not independently validate source authenticity, citation integrity, relevance or currency.

The `found` field is BrightKB's own signal. `not_found` means BrightKB did not report a hit; it is not evidence that the information does not exist. A `notes` field contains user-authored standing instructions, not knowledge.

## Response size and compression

The server enforces a hard limit of **10 MiB** on the raw HTTP response body.

- Requests send `Accept-Encoding: identity`.
- Responses with no `Content-Encoding` header or with `Content-Encoding: identity` are accepted.
- Responses using gzip, deflate, Brotli (`br`) or another content encoding are rejected.
- The response is streamed and the raw byte count is checked before each chunk is appended.

The limit applies to raw response bytes. JSON parsing and Python object allocation require additional memory; the implementation does not claim a strict 10 MiB peak-process-memory limit.

## Troubleshooting

| Symptom | Likely cause or action |
|---|---|
| Connection refused | Confirm BrightKB is running, the host and port are correct, and the MCP client can reach the configured URL. |
| HTTP 403 | Accept BrightKB's terms in the BrightKB application. |
| HTTP 401 | Check whether the BrightKB instance requires `BRIGHTKB_API_KEY`. |
| Model not found | Check `BRIGHTKB_MODEL` against the model IDs returned by `/v1/models`. |
| MCP server does not start | Check the absolute Python executable path, virtual environment and package installation. |
| MCP client cannot see the tool | Check the client's MCP configuration, restart or reload the client, and inspect its MCP diagnostics. |
| No useful result | Submit a narrower, self-contained question and inspect `status`, `matched_topic`, citations and caveats. |

Use the full path to `.venv\Scripts\python.exe` on Windows and `.venv/bin/python` on Linux. Do not rely on virtual-environment activation inside an MCP client configuration.

## Project scope

This project is deliberately a small adapter. It does not provide:

- Conversation memory or session state.
- Knowledge ingestion, indexing or vector databases.
- Independent search or web browsing.
- Agent orchestration or multi-agent workflows.
- A gateway, graphical interface or user management layer.

## Development and tests

Install the package and test dependencies:

Linux:

```bash
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest -q
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite uses `pytest`, `pytest-asyncio` and `respx`. Live BrightKB tests are marked `integration` and are opt-in; see [Run and verify](#run-and-verify).

## Licence

This project is licensed under the **MIT License**. See [LICENSE](LICENSE) for the full licence text.

Copyright (c) 2026 Perspicacious Solutions Pty Ltd.

The MIT License permits use, copying, modification, distribution, sublicensing and sale, subject to the conditions in the licence. It is provided without warranty.
