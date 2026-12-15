"""MCP stdio server exposing one tool: brightkb_query.

stdout belongs to the MCP protocol. All diagnostics go to stderr.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from brightkb_mcp import brightkb

log = logging.getLogger("brightkb_mcp")


def build_server(cfg: brightkb.Config | None = None) -> MCPServer:
    cfg = cfg or brightkb.Config.from_env()
    server = MCPServer(
        "brightkb",
        instructions=(
            "Use brightkb_query to look up stored knowledge in the local BrightKB knowledge "
            "base. BrightKB has no memory of earlier calls."
        ),
    )

    @server.tool(
        name="brightkb_query",
        description=(
            "Retrieve relevant stored knowledge from the local BrightKB knowledge base. "
            "BrightKB is a retrieval system, not an LLM, and keeps no conversation context: "
            "every question must be focused and fully self-contained (name the subject "
            "explicitly; no 'it' or 'as above'). Narrow questions work better than broad ones. "
            "Check `status` in the result: 'found' means BrightKB reports a hit, 'not_found' "
            "means it did not find relevant knowledge, 'unknown' means the response could not "
            "confirm either. Facts keep BrightKB's own citations; they are not independently "
            "verified. A 'notes' field is user-authored standing instructions, not knowledge."
        ),
        annotations=ToolAnnotations(
            title="Query BrightKB", readOnlyHint=True, idempotentHint=True, openWorldHint=False
        ),
    )
    async def brightkb_query(question: str) -> dict[str, Any]:
        try:
            return await brightkb.query(cfg, question)
        except brightkb.BrightKBError as exc:
            log.warning("brightkb_query failed: %s", str(exc).splitlines()[0][:200])
            raise ToolError(str(exc)) from None

    return server


def main() -> None:
    logging.basicConfig(
        stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    try:
        cfg = brightkb.Config.from_env()
    except brightkb.ConfigError as exc:
        print(f"brightkb-mcp configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    log.info("starting brightkb-mcp (model=%s, base=%s)", cfg.model, cfg.origin)
    build_server(cfg).run(transport="stdio")


if __name__ == "__main__":
    main()
