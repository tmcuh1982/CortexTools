import asyncio
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from cortextools.access import permissions
from cortextools.pagequay import PageQuay
from cortextools.registry import fingerprint, verified


def test_grant():
    p = SimpleNamespace(person="demo", site="BE", device="test")
    grants = {("demo", "BE", "test"): frozenset({"search"})}
    assert permissions(lambda: p, lambda _: True, grants) == {"search"}
    assert not permissions(lambda: p, lambda _: False, grants)
    p.device = "unknown"
    assert not permissions(lambda: p, lambda _: True, grants)
    assert not permissions(lambda: None, lambda _: True, grants)


def test_scripts(tmp_path):
    root = Path(__file__).parents[1] / "scripts"
    manifest = json.loads((root / "approved.json").read_text())
    assert set(manifest) == {"calcul.py", "date_heure.py"}
    assert all(verified(root, n, manifest) for n in manifest)
    path = tmp_path / "demo.py"
    path.write_text("raise SystemExit(1)")
    catalog = {path.name: fingerprint(tmp_path, path.name)}
    path.write_text("pass")
    assert not verified(tmp_path, path.name, catalog)
    assert not verified(tmp_path, "../demo.py", catalog)


def test_web():
    url = "https://example.org/robot"
    search = AsyncMock(
        return_value={
            "results": [
                {"exact_url": url, "title": "Robot"},
                {"url": "http://127.0.0.1/"},
            ]
        }
    )
    read = AsyncMock(return_value={"url": url, "observations": ["extrait"]})
    grants = {"search", "read"}
    gate = PageQuay(
        search, read, lambda actor, action: actor == "demo" and action in grants
    )

    def confirm(p):
        return asyncio.run(gate.confirm("demo", p))

    for value in ("secret", "person@example.org", "123456789", "hello\nworld"):
        with pytest.raises(ValueError):
            gate.propose("demo", "search", value)
    with pytest.raises(PermissionError):
        gate.propose("demo", "read", url)
    with pytest.raises(PermissionError):
        gate.propose("other", "search", "robot")
    for field in ({"value": "changed"}, {"nonce": "bad"}, {"action": "read"}):
        p = gate.propose("demo", "search", "robot")
        with pytest.raises(PermissionError):
            confirm(replace(p, **field))
    with patch("cortextools.pagequay.monotonic", return_value=1):
        p = gate.propose("demo", "search", "robot")
    with (
        patch("cortextools.pagequay.monotonic", return_value=62),
        pytest.raises(PermissionError),
    ):
        confirm(p)
    search.assert_not_called()
    p = gate.propose("demo", "search", "robot")
    assert confirm(p) == [{"url": url, "title": "Robot", "text": ""}]
    with pytest.raises(PermissionError):
        confirm(p)
    search.assert_awaited_once_with("robot")
    read.assert_not_called()
    assert confirm(gate.propose("demo", "read", url))[0]["text"] == "extrait"
    p = gate.propose("demo", "search", "robot")
    grants.clear()
    with pytest.raises(PermissionError):
        confirm(p)
    search.assert_awaited_once()


def test_reachy_adapter():
    from cortextools.reachy import ReachyTools

    grants = {"chat", "calculate", "search"}
    search = AsyncMock(return_value={"results": []})
    gate = PageQuay(search, AsyncMock(), lambda actor, action: action in grants)
    adapter = ReachyTools("demo", lambda: frozenset(grants), web=gate)
    mux = AsyncMock(return_value="Bonjour")
    question = SimpleNamespace(message="Calcule 4 fois 7", history=[])
    assert asyncio.run(adapter.chat(question, None, mux)) == "Le résultat est 28."
    mux.assert_not_called()
    question.message = "Bonjour"
    assert asyncio.run(adapter.chat(question, None, mux)) == "Bonjour"
    mux.assert_awaited_once()
    request = asyncio.run(adapter.prepare(b'{"action":"search","value":"demo"}'))
    search.assert_not_called()
    assert asyncio.run(adapter.confirm(request.encode())) == "[]"
    search.assert_awaited_once_with("demo")
    grants.clear()
    with pytest.raises(PermissionError):
        asyncio.run(adapter.chat(question, None, mux))
