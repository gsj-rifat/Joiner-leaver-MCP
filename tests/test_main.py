# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from jml_mcp import __main__ as entrypoint


class _FakeApp:
    def __init__(self) -> None:
        self.run_args: dict[str, object] = {}

    def run(self, **kwargs: object) -> None:
        self.run_args = kwargs


def test_main_serves_streamable_http_on_the_configured_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _FakeApp()
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_PORT", "8123")
    monkeypatch.setattr(entrypoint, "build_app", lambda settings: app)
    entrypoint.main()
    assert app.run_args == {"transport": "http", "host": "127.0.0.1", "port": 8123}
