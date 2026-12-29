"""One instance per authenticated owner. No device identities from the request body."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from typing import Any

from .bridge import History, converse
from .pagequay import PageQuay, Proposal


class ReachyTools:
    def __init__(
        self,
        actor: str,
        grants: Callable[[], frozenset[str]],
        *,
        web: PageQuay | None = None,
        zone: str | None = None,
    ):
        if not actor:
            raise PermissionError
        self.actor = actor
        self.grants = grants
        self.web = web
        self.zone = zone

    async def chat(
        self, turn: Any, config: object, provider: Callable[[Any, Any], Awaitable[str]]
    ) -> str:
        async def mux(message: str, history: History) -> str:
            if "chat" not in self.grants():
                raise PermissionError
            filtered = type(turn)(
                message=message,
                history=[{"question": q, "answer": a} for q, a in history],
            )
            return await provider(config, filtered)

        grants = self.grants()
        result = await converse(
            turn.message,
            [(p.question, p.answer) for p in turn.history],
            allowed=grants,
            mux=mux,
            zone=self.zone,
        )
        if not grants or grants != self.grants():
            raise PermissionError
        return result

    async def prepare(self, data: bytes) -> str:
        action = json.loads(data)
        if (
            not isinstance(action, dict)
            or set(action) != {"action", "value"}
            or not all(isinstance(v, str) for v in action.values())
        ):
            raise ValueError
        if not self.web or action["action"] not in self.grants():
            raise PermissionError
        return json.dumps(asdict(self.web.propose(self.actor, **action)))

    async def confirm(self, data: bytes) -> str:
        kwargs = json.loads(data)
        if not isinstance(kwargs, dict) or not all(
            isinstance(v, str) for v in kwargs.values()
        ):
            raise ValueError
        proposal = Proposal(**kwargs)
        if not self.web or proposal.action not in self.grants():
            raise PermissionError
        rows = await self.web.confirm(self.actor, proposal)
        if proposal.action not in self.grants():
            raise PermissionError
        return json.dumps(rows)
