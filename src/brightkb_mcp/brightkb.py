"""BrightKB HTTP client and response normalisation.

BrightKB is a retrieval system behind an OpenAI-style Chat Completions endpoint.
It reads only the last user message, so each call sends exactly one
self-contained user message and nothing else (no system prompt, no history).
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any

import httpx

log = logging.getLogger("brightkb_mcp")

DEFAULT_BASE_URL = "http://127.0.0.1:27495/v1"
DEFAULT_MODEL = "ika-knowledge-base"
DEFAULT_TIMEOUT = 30.0
SNIPPET_CHARS = 500

# Inner-JSON fields the spec asks us to preserve at the top level of the result.
KNOWN_FIELDS = (
    "question",
    "found",
    "matched_topic",
    "message",
    "summary",
    "answer",
    "facts",
    "products",
    "concept_map_url",
    "notes",
)


class BrightKBError(Exception):
    """A failure whose message is safe to show to the calling agent."""


@dataclass(frozen=True)
class Config:
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    timeout: float = DEFAULT_TIMEOUT
    api_key: str = ""

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Config:
        env = os.environ if env is None else env
        raw_timeout = env.get("BRIGHTKB_TIMEOUT_SECONDS", "").strip()
        try:
            timeout = float(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT
        except ValueError:
            raise ValueError(
                f"BRIGHTKB_TIMEOUT_SECONDS must be a number, got {raw_timeout!r}"
            ) from None
        if timeout <= 0:
            raise ValueError("BRIGHTKB_TIMEOUT_SECONDS must be greater than 0")
        return cls(
            base_url=(env.get("BRIGHTKB_BASE_URL", "").strip() or DEFAULT_BASE_URL).rstrip("/"),
            model=env.get("BRIGHTKB_MODEL", "").strip() or DEFAULT_MODEL,
            timeout=timeout,
            api_key=env.get("BRIGHTKB_API_KEY", "").strip(),
        )

    @property
    def origin(self) -> str:
        """scheme://host:port only, for error messages (drops any userinfo/path)."""
        u = httpx.URL(self.base_url)
        port = f":{u.port}" if u.port else ""
        return f"{u.scheme}://{u.host}{port}"


def _snippet(text: str) -> str:
    text = text.strip()
    if len(text) > SNIPPET_CHARS:
        return text[:SNIPPET_CHARS] + f"... [truncated, {len(text)} chars total]"
    return text


def _headers(cfg: Config) -> dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"
    return headers


async def _post(cfg: Config, question: str) -> httpx.Response:
    payload = {
        "model": cfg.model,
        "messages": [{"role": "user", "content": question}],
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout) as client:
            return await client.post(
                f"{cfg.base_url}/chat/completions", json=payload, headers=_headers(cfg)
            )
    except httpx.ConnectError:
        raise BrightKBError(
            f"Cannot connect to BrightKB at {cfg.origin}. Check that BrightKB is running "
            "and that BRIGHTKB_BASE_URL is correct."
        ) from None
    except httpx.TimeoutException:
        raise BrightKBError(
            f"BrightKB at {cfg.origin} did not respond within {cfg.timeout:g}s "
            "(BRIGHTKB_TIMEOUT_SECONDS)."
        ) from None
    except httpx.HTTPError as exc:
        raise BrightKBError(
            f"HTTP error talking to BrightKB at {cfg.origin}: {type(exc).__name__}."
        ) from None


def _check_status(resp: httpx.Response) -> None:
    if resp.status_code == 403:
        raise BrightKBError(
            "BrightKB returned HTTP 403. BrightKB requires its terms to be accepted in its own "
            "application interface before the API will answer. Open the BrightKB app, accept "
            "the terms, then retry. This server does not and cannot bypass that step."
        )
    if resp.status_code >= 400:
        raise BrightKBError(
            f"BrightKB returned HTTP {resp.status_code}. Response body: {_snippet(resp.text)!r}"
        )


def extract_content(resp: httpx.Response) -> tuple[dict[str, Any], Any, Any]:
    """Return (inner_json_object, top_level_sources, top_level_products)."""
    try:
        body = resp.json()
    except ValueError:
        raise BrightKBError(
            "BrightKB returned a non-JSON HTTP body. "
            f"Body (truncated): {_snippet(resp.text)!r}"
        ) from None
    if not isinstance(body, dict):
        raise BrightKBError(
            f"Unexpected Chat Completions response: top level is {type(body).__name__}, "
            f"expected an object. Body (truncated): {_snippet(resp.text)!r}"
        )

    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise BrightKBError(
            "Unexpected Chat Completions response structure: choices[0].message.content is "
            f"missing. Top-level keys: {sorted(body)}. Body (truncated): {_snippet(resp.text)!r}"
        ) from None
    if not isinstance(content, str):
        raise BrightKBError(
            "Unexpected Chat Completions response structure: choices[0].message.content is "
            f"{type(content).__name__}, expected a JSON string."
        )

    try:
        inner = json.loads(content)
    except json.JSONDecodeError as exc:
        raise BrightKBError(
            f"BrightKB returned malformed JSON in choices[0].message.content ({exc}). "
            f"Raw content (truncated): {_snippet(content)!r}"
        ) from None
    if not isinstance(inner, dict):
        raise BrightKBError(
            f"BrightKB content parsed as JSON {type(inner).__name__}, expected an object. "
            f"Raw content (truncated): {_snippet(content)!r}"
        )
    return inner, body.get("sources"), body.get("products")


def normalise(inner: dict[str, Any], api_sources: Any, api_products: Any) -> dict[str, Any]:
    """Shape BrightKB output for an agent without altering or inventing content.

    Known fields are copied unchanged. Anything else BrightKB sent goes under
    `other_fields`. Top-level `sources`/`products` live under `api_sources` /
    `api_products` because the inner JSON also has a `products` field.
    """
    caveats = [
        "Content and source metadata are reported by BrightKB as-is; this MCP server has not "
        "independently verified any fact, citation or URL."
    ]

    found = inner.get("found")
    if found is True:
        status = "found"
    elif found is False:
        status = "not_found"
        caveats.append("found=false: BrightKB did not find relevant knowledge. Do not treat any "
                       "text below as retrieved knowledge.")
    else:
        status = "unknown"
        caveats.append("BrightKB response has no boolean 'found' field; retrieval success cannot "
                       "be confirmed.")

    if "matched_topic" in inner and not inner["matched_topic"]:
        caveats.append("matched_topic is false/empty: BrightKB did not report an exact topic "
                       "match.")
    if inner.get("notes"):
        caveats.append("'notes' holds user-authored standing instructions stored in BrightKB. "
                       "They are not a knowledge fact and not evidence for the answer.")

    result: dict[str, Any] = {"status": status, "caveats": caveats}
    for key in KNOWN_FIELDS:
        if key in inner:
            result[key] = inner[key]
    other = {k: v for k, v in inner.items() if k not in KNOWN_FIELDS}
    if other:
        result["other_fields"] = other
    if api_sources is not None:
        result["api_sources"] = api_sources
    if api_products is not None:
        result["api_products"] = api_products
    return result


async def query(cfg: Config, question: str) -> dict[str, Any]:
    if not isinstance(question, str) or not question.strip():
        raise BrightKBError("question must be a non-empty string.")
    question = question.strip()
    log.info("BrightKB query (%d chars) -> %s", len(question), cfg.origin)
    resp = await _post(cfg, question)
    _check_status(resp)
    inner, sources, products = extract_content(resp)
    return normalise(inner, sources, products)
