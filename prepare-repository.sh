
#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$HOME/Projects/brightkb-mcp"
cd "$ROOT"

[[ -d .git ]] || {
    echo "ERROR: Not a Git repository: $ROOT"
    exit 1
}

# Refuse to mix this operation with existing changes.
if [[ -n "$(git status --porcelain)" ]]; then
    echo "ERROR: Working tree is not clean."
    echo "Commit or stash existing changes before proceeding."
    exit 1
fi

mkdir -p .github/workflows docs

create_file() {
    local path="$1"
    if [[ -e "$path" ]]; then
        echo "PRESERVED: $path already exists"
        return
    fi
    cat > "$path"
    echo "CREATED: $path"
}

# --------------------------------------------------
# GitHub Actions: test supported Python versions
# --------------------------------------------------

create_file .github/workflows/tests.yml <<'EOF'
name: Tests

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  test:
    name: Python ${{ matrix.python-version }}
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.11", "3.12", "3.13", "3.14"]

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: pip

      - name: Install project and test dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -e ".[test]"

      - name: Run tests
        run: python -m pytest -v

      - name: Build distributions
        if: matrix.python-version == '3.14'
        run: |
          python -m pip install build twine
          python -m build
          python -m twine check dist/*
EOF

# --------------------------------------------------
# Security policy
# --------------------------------------------------

create_file SECURITY.md <<'EOF'
# Security Policy

## Supported Versions

Security fixes will normally target the latest version on the main branch.
No formal release support policy has been established yet.

## Reporting a Vulnerability

Do not disclose credentials, personal information or exploitable
vulnerability details in a public issue.

Use GitHub's private vulnerability reporting facility if enabled
for this repository.

If private reporting is unavailable, contact the repository owner
through a private channel before publishing technical details.

## Security Considerations

BrightKB MCP is a local stdio adapter. It sends queries to the
configured BrightKB HTTP endpoint.

Users should:

- Keep BrightKB bound to localhost unless remote access is required.
- Avoid exposing the BrightKB API to untrusted networks.
- Keep API credentials out of source code and configuration examples.
- Supply credentials through environment variables.
- Avoid logging retrieved knowledge or sensitive query content.
- Review information returned by BrightKB before relying on it.

The MCP server does not independently verify retrieved facts,
citations, source URLs or source authenticity.

## Scope

Security reports concerning this repository should identify:

- The affected version or commit.
- The affected component.
- Reproduction steps.
- Potential impact.
- Any relevant mitigation.

Do not include live credentials or confidential BrightKB data.
EOF

# --------------------------------------------------
# Contribution guidance
# --------------------------------------------------

create_file CONTRIBUTING.md <<'EOF'
# Contributing

## Scope

BrightKB MCP is deliberately a lightweight adapter between
MCP-compatible agents and BrightKB knowledge retrieval.

Contributions should preserve this separation.

The project does not intend to implement:

- Conversation memory.
- Independent knowledge indexing.
- Vector databases.
- Agent orchestration.
- Web search.
- A general-purpose retrieval platform.

## Development Setup

Python 3.11 or later is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
```

## Tests

Run the mocked and protocol tests:

```bash
python -m pytest -v
```

Live integration tests require a running BrightKB instance:

```bash
BRIGHTKB_INTEGRATION=1 \
BRIGHTKB_TEST_QUESTION="A question BrightKB can answer" \
python -m pytest -m integration -v -s
```

Do not make live BrightKB access a requirement for ordinary CI.

## Contribution Requirements

Changes should:

1. Preserve existing behaviour unless a change is intentional.
2. Include tests for new behaviour.
3. Avoid logging credentials or retrieved sensitive content.
4. Preserve original BrightKB source metadata.
5. Distinguish retrieval from factual verification.
6. Avoid introducing unnecessary dependencies.
7. Update documentation when configuration or behaviour changes.

## Pull Requests

Describe:

- The problem being addressed.
- The implementation.
- Tests performed.
- Compatibility implications.
- Any known limitations.
EOF

# --------------------------------------------------
# Architecture documentation
# --------------------------------------------------

create_file docs/architecture.md <<'EOF'
# Architecture

## Responsibility Boundaries

BrightKB MCP is an adapter, not an independent knowledge engine.

```text
AI Agent
   |
   | MCP stdio
   v
BrightKB MCP
   |
   | HTTP Chat Completions request
   v
BrightKB
   |
   v
Retrieved knowledge and source metadata
```

## Components

### AI Agent

Responsible for:

- Conversation context.
- Constructing self-contained queries.
- Reasoning and synthesis.
- Evaluating evidence quality.
- Communicating uncertainty.

### BrightKB MCP

Responsible for:

- Exposing the brightkb_query MCP tool.
- Sending a single self-contained user message.
- Handling HTTP communication.
- Normalising the BrightKB response.
- Preserving returned fields and citations.
- Reporting transport and response errors.

### BrightKB

Responsible for:

- Knowledge retrieval.
- Returning retrieved content.
- Returning its own retrieval status and source metadata.

## Stateless Retrieval

BrightKB does not retain conversational context between requests.

Each query must contain the information necessary to identify
the subject and retrieve relevant knowledge.

The MCP adapter does not implement conversation memory.

## Evidence Boundary

A successful retrieval is not proof of factual accuracy.

The following distinctions must be preserved:

- Retrieved: returned by BrightKB.
- Supported: accompanied by identifiable supporting evidence.
- Verified: independently checked against an appropriate source.

BrightKB MCP must not promote retrieved content to verified status.
EOF

# --------------------------------------------------
# Evidence quality guidance
# --------------------------------------------------

create_file docs/evidence-quality.md <<'EOF'
# Evidence Quality

## Purpose

BrightKB MCP transports retrieved information. It does not
independently establish the truth of retrieved claims.

## Required Distinctions

### Retrieved

Information returned by BrightKB.

### Supported

A claim for which an identifiable source provides relevant
support.

### Verified

A claim independently checked against an appropriate source.

These terms must not be used interchangeably.

## Citation Integrity

Agents using BrightKB should:

1. Preserve the relationship between individual claims and citations.
2. Avoid combining unrelated claims under one citation.
3. Identify missing URLs, page references and publication details.
4. Distinguish primary research from secondary commentary.
5. Identify AI-generated and unattributed sources.
6. Treat source metadata as unverified until independently checked.
7. Mark unsupported claims as unverified.
8. Avoid inventing missing bibliographic information.

## Retrieval Status

A BrightKB status of `found` means BrightKB reports a retrieval hit.

It does not establish:

- Relevance.
- Source authenticity.
- Citation accuracy.
- Scientific validity.
- Completeness.
- Currentness.

A `not_found` status must not be presented as a successful retrieval.
EOF

# --------------------------------------------------
# Troubleshooting
# --------------------------------------------------

create_file docs/troubleshooting.md <<'EOF'
# Troubleshooting

## HTTP 403

BrightKB requires its terms to be accepted in its own application.

Open BrightKB, accept the terms and retry.

## Connection Refused

Check that BrightKB is running and that BRIGHTKB_BASE_URL
points to the correct API endpoint.

Default:

http://127.0.0.1:27495/v1

## Timeout

Increase BRIGHTKB_TIMEOUT_SECONDS if the BrightKB service
requires more time to process a query.

## No Relevant Knowledge

Use a focused, self-contained question.

Avoid references such as:

- "What about that?"
- "Tell me more."
- "As discussed earlier."

Name the subject explicitly and include the relevant context.

## MCP Client Does Not Connect

Check:

- The Python executable path.
- The virtual environment.
- The MCP client's stdio configuration.
- Environment variables.
- Client-specific MCP configuration syntax.

The server uses stdout for MCP protocol traffic.
Diagnostics are written to stderr.

## Live Integration Tests

Live tests require a running BrightKB service and are not
expected to run in GitHub-hosted CI.
EOF

echo
echo "Repository support files prepared."
echo
git status --short
echo
echo "Review before staging or committing."
