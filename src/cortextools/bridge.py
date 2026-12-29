"""Integration with the CortexReachy conversation adapter for CortexMux."""

from collections.abc import Awaitable, Callable, Sequence

from . import reply

type History = Sequence[tuple[str, str]]


async def converse(
    message: str,
    history: History,
    *,
    allowed: frozenset[str],
    mux: Callable[[str, History], Awaitable[str]],
    zone: str | None = None,
) -> str:
    """Only call after host authorization. Exclude local turns from model context."""
    answer = reply(message, allowed=allowed, zone=zone)
    if answer is not None:
        return answer
    public_history = [(q, a) for q, a in history if reply(q) is None]
    return await mux(message, public_history)
