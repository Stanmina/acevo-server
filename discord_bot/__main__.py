"""Run the bot with ``python3 -m discord_bot``."""

from __future__ import annotations

import logging
import sys

from .config import Settings
from .dashboard import DashboardClient


def main() -> int:
    settings = Settings.from_env()
    if not settings.token:
        print("DISCORD_BOT_TOKEN (or DISCORD_TOKEN) is not set.", file=sys.stderr)
        return 2

    try:
        from .bot import AcevoBot
    except ImportError as exc:
        print(f"discord.py is required: install discord_bot/requirements.txt ({exc})", file=sys.stderr)
        return 2

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    dashboard = DashboardClient(
        settings.dashboard_url,
        settings.dashboard_user,
        settings.dashboard_password,
    )
    AcevoBot(settings, dashboard).run(settings.token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
