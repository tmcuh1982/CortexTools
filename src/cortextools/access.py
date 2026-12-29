"""Per-principal grants, independent from public-chat and memory rights."""

from collections.abc import Callable, Mapping
from typing import Protocol


class Principal(Protocol):
    @property
    def person(self) -> str | None: ...
    @property
    def site(self) -> str: ...
    @property
    def device(self) -> str: ...


def permissions[P: Principal](
    resolve: Callable[[], P | None],
    public_chat: Callable[[P], bool],
    grants: Mapping[tuple[str, str, str], frozenset[str]],
) -> frozenset[str]:
    """Resolve current identity on every check, including before delivery."""
    p = resolve()
    if p is None or not p.person or public_chat(p) is not True:
        return frozenset()
    return grants.get((p.person, p.site, p.device), frozenset())
