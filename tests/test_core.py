import asyncio
from datetime import UTC, datetime

import pytest

from cortextools import calculate, get_datetime, reply
from cortextools.bridge import converse


@pytest.mark.parametrize(
    "expr,expected",
    [
        ("1,2 plus 3,4", "4,6"),
        ("(12 - 2) × 3", "30"),
        ("trois fois quatre", "12"),
        ("-5 + 2 * 3", "1"),
        ("12 divisé par 5", "2,4"),
        ("0.1+0.2", "0,3"),
        ("8x7", "56"),
    ],
)
def test_arithmetic(expr, expected):
    assert calculate(expr) == expected


@pytest.mark.parametrize(
    "expr",
    [
        "1/0",
        "4**9",
        "8//2",
        "2**99999",
        "x.y",
        "exit()",
        "0xFF",
        "1e5",
        "1" * 40,
        "1+" * 45 + "1",
        "(" * 200,
    ],
)
def test_invalid(expr):
    with pytest.raises(ValueError):
        calculate(expr)


def test_clock():
    fixed = datetime(2024, 2, 28, 23, 5, tzinfo=UTC)
    assert (
        reply(
            "Jarvis, date et heure ?",
            now=fixed,
            zone="Europe/Paris",
            allowed=frozenset({"get_datetime"}),
        )
        == "Nous sommes le jeudi 29 février 2024. Il est 0 h 05."
    )
    assert get_datetime("UTC", now=fixed) == fixed
    with pytest.raises(ValueError):
        get_datetime(now=datetime(2024, 1, 1))


def test_denied_and_context():
    calls = []

    async def mux(q, h):
        calls.append((q, h))
        return "ok"

    def ask(q, grants=()):
        return asyncio.run(
            converse(
                q,
                [
                    ("Quelle heure est-il ?", "12 h"),
                    ("Calcule 4+2", "6"),
                    ("Bonjour", "Salut"),
                ],
                allowed=frozenset(grants),
                mux=mux,
            )
        )

    assert "refusé" in ask("Quelle heure est-il ?")
    assert "non autorisé" in ask("Calcule 4+2")
    assert "impossible" in ask("Calcule 4/0", ["calculate"])
    assert ask("Combien font 2 fois 9 ?", ["calculate"]) == "Le résultat est 18."
    assert not calls
    assert ask("Une histoire") == "ok"
    assert calls == [("Une histoire", [("Bonjour", "Salut")])]
