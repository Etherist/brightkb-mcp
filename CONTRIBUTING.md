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
