"""One-use public search and reading approvals. No HTTP client or credentials here."""

import asyncio
import re
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic
from typing import Any
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Proposal:
    action: str
    value: str
    nonce: str


def public_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return bool(
            len(url) <= 500
            and url.isascii()
            and url.isprintable()
            and re.fullmatch(r"https://[a-zA-Z0-9.-]+/[a-zA-Z0-9._~%/+@-]*", url)
            and re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", parts.hostname or "")
            and not (parts.hostname or "").endswith(
                (".internal", ".local", ".localhost", ".lan", ".home", ".ts.net")
            )
        )
    except ValueError:
        return False


def query_ok(text: str) -> bool:
    return bool(
        2 <= len(text) <= 160
        and text == text.strip()
        and text.isprintable()
        and re.fullmatch(r"[\w ’'+,?!()-]+", text)
        and not re.search(
            r"\d{7}|\w{40}|\b(?:token|secret|password|mot de passe|api_key)\b",
            text,
            re.IGNORECASE,
        )
    )


class PageQuay:
    """Single-event-loop gate. The host supplies trusted actor and public-only transports."""

    def __init__(
        self,
        search: Callable[[str], Awaitable[dict[str, Any]]],
        read: Callable[[str], Awaitable[dict[str, Any]]],
        check: Callable[[str, str], bool],
    ):
        self.search = search
        self.read = read
        self.check = check
        self.pending: dict[str, tuple[float, Proposal]] = {}
        self.links: dict[str, tuple[float, set[str]]] = {}

    def propose(self, actor: str, action: str, value: str) -> Proposal:
        self.pending.pop(actor, None)
        if not actor or not self.check(actor, action):
            raise PermissionError
        if action == "search":
            if not query_ok(value):
                raise ValueError
        elif action == "read":
            expires, urls = self.links.get(actor, (0.0, set()))
            if expires <= monotonic() or value not in urls or not public_url(value):
                raise PermissionError
        else:
            raise PermissionError
        proposal = Proposal(action, value, secrets.token_urlsafe(24))
        self.pending[actor] = (monotonic() + 60, proposal)
        return proposal

    async def confirm(self, actor: str, item: Proposal) -> list[dict[str, str]]:
        pending = self.pending.pop(actor, None)
        if (
            not pending
            or pending[0] <= monotonic()
            or pending[1] != item
            or not self.check(actor, item.action)
        ):
            raise PermissionError
        async with asyncio.timeout(60):
            if item.action == "search":
                data = await self.search(item.value)
                if (
                    data.get("partial")
                    or data.get("engine_errors")
                    or not isinstance(data.get("results"), list)
                ):
                    raise ValueError
                rows = []
                for result in data["results"][:5]:
                    url = result.get("exact_url") or result.get("url")
                    if isinstance(url, str) and public_url(url):
                        rows.append(
                            {
                                "url": url,
                                "title": str(result.get("title", ""))[:180],
                                "text": str(result.get("snippet", ""))[:400],
                            }
                        )
            else:
                data = await self.read(item.value)
                if data.get("url") != item.value or not isinstance(
                    data.get("observations"), list
                ):
                    raise ValueError
                rows = [
                    {
                        "url": item.value,
                        "title": "Extrait",
                        "text": " ".join(data["observations"][:20])[:3000],
                    }
                ]
        if not self.check(actor, item.action):
            raise PermissionError
        if item.action == "search":
            self.links[actor] = (monotonic() + 300, {row["url"] for row in rows})
        return rows
