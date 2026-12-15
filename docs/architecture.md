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

BrightKB retrieval requests do not use conversational context from
previous MCP calls. Each query must contain the information necessary
to identify the subject and retrieve relevant knowledge.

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
