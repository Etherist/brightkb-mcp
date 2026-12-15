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
- Supply credentials through environment variables (`BRIGHTKB_API_KEY`), not in URLs.
- Avoid logging retrieved knowledge or sensitive query content.
- Review information returned by BrightKB before relying on it.

The MCP server does not independently verify retrieved facts,
citations, source URLs or source authenticity.

### Built-in protections

- **Credential isolation**: API keys are only accepted via `BRIGHTKB_API_KEY` environment variable; URLs with embedded credentials are rejected.
- **No credential leakage**: Error messages never include API keys, authorization headers, or response bodies that might contain sensitive data.
- **URL validation**: Only `http://` and `https://` schemes are accepted; `file://`, `ftp://`, and other schemes are rejected. Invalid ports and malformed URLs are rejected.
- **Compression disabled**: Requests send `Accept-Encoding: identity`; only `identity` or absent `Content-Encoding` is accepted. Unexpected encodings (`gzip`, `deflate`, `br`, etc.) are rejected.
- **Streaming response size limit**: Responses larger than 10 MiB are rejected by counting actual raw bytes received during streaming, regardless of `Content-Length` header presence or accuracy. This prevents decompression bombs and bounds peak memory during streaming.
- **Granular timeouts**: Separate connect, read, write, and pool timeouts prevent hangs.
## Scope

Security reports concerning this repository should identify:

- The affected version or commit.
- The affected component.
- Reproduction steps.
- Potential impact.
- Any relevant mitigation.

Do not include live credentials or confidential BrightKB data.
