"""Bot settings from the environment, without importing ``discord``."""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_DASHBOARD_URL = "http://127.0.0.1:8090"

_TRUE = {"1", "true", "yes", "y", "on"}


def _first(env, *names: str, default: str = "") -> str:
    for name in names:
        value = env.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return default


def _int_or_none(value: str) -> int | None:
    try:
        return int(str(value).strip()) if str(value).strip() else None
    except ValueError:
        return None


def _flag(value: str) -> bool:
    return str(value).strip().lower() in _TRUE


@dataclass(frozen=True)
class Settings:
    """Everything the bot needs to reach Discord and the dashboard."""

    token: str
    dashboard_url: str = DEFAULT_DASHBOARD_URL
    dashboard_user: str = ""
    dashboard_password: str = ""
    admin_role_id: int | None = None
    allow_change_with_players: bool = False
    guild_id: int | None = None

    @classmethod
    def from_env(cls, env=None) -> "Settings":
        env = os.environ if env is None else env
        return cls(
            token=_first(env, "DISCORD_BOT_TOKEN", "DISCORD_TOKEN"),
            dashboard_url=_first(
                env,
                "ACEVO_DASHBOARD_URL",
                "DASHBOARD_URL",
                default=DEFAULT_DASHBOARD_URL,
            ).rstrip("/"),
            dashboard_user=_first(env, "ACEVO_DASHBOARD_USER", "DASHBOARD_USER"),
            dashboard_password=_first(env, "ACEVO_DASHBOARD_PASSWORD", "DASHBOARD_PASSWORD"),
            admin_role_id=_int_or_none(_first(env, "DISCORD_ADMIN_ROLE_ID")),
            allow_change_with_players=_flag(_first(env, "DISCORD_ALLOW_TRACK_CHANGE_WITH_PLAYERS")),
            guild_id=_int_or_none(_first(env, "DISCORD_GUILD_ID")),
        )
