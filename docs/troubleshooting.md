# Troubleshooting

## HTTP 403

BrightKB requires its terms to be accepted in its own application.

Open BrightKB, accept the terms and retry.

## HTTP 401

Authentication failed. Check that `BRIGHTKB_API_KEY` is set correctly
and matches the BrightKB instance's expected credentials.

## Connection Refused

Check that BrightKB is running and that BRIGHTKB_BASE_URL
points to the correct API endpoint.

Default:

http://127.0.0.1:27495/v1

## Timeout

Increase BRIGHTKB_TIMEOUT_SECONDS if the BrightKB service
requires more time to process a query.

## Invalid Configuration

The server validates configuration at startup:

- `BRIGHTKB_BASE_URL` must use `http://` or `https://` scheme.
- `BRIGHTKB_BASE_URL` must include a host (not just a scheme).
- `BRIGHTKB_BASE_URL` must specify a valid TCP port (1–65535) if a port is given.
- Credentials must not be embedded in `BRIGHTKB_BASE_URL`; use `BRIGHTKB_API_KEY` instead.
- `BRIGHTKB_TIMEOUT_SECONDS` must be a positive number.

Check the stderr output for the specific configuration error.

## Invalid Port

If the configured port is outside the valid range (1–65535), is non-numeric,
or the URL is malformed (e.g. unbalanced IPv6 brackets), the server will
exit with an error message indicating the problem.
## Oversized Response

BrightKB responses are limited to 10 MiB of raw response bytes. If you encounter this error,
the knowledge base returned an unusually large response. Consider
narrowing your query or contacting the BrightKB administrator.

## Unexpected Content Encoding

The server only accepts uncompressed responses. BrightKB must be configured to send
`Content-Encoding: identity` or no `Content-Encoding` header. Responses with
`gzip`, `deflate`, `br`, or other encodings will be rejected with an error like:

```
BrightKB returned unexpected Content-Encoding: gzip. This server only accepts identity encoding.
```

If you encounter this error, check that BrightKB is configured to respond without compression.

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
