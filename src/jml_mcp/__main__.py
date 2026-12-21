# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Run the server: `uv run python -m jml_mcp`. Streamable HTTP on the configured host and port."""

from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_app


def main() -> None:
    settings = Settings()
    build_app(settings).run(transport="http", host=settings.mcp_host, port=settings.mcp_port)


if __name__ == "__main__":
    main()
