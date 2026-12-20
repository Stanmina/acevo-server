"""Discord-ready text built from dashboard payloads (standard library only)."""

from __future__ import annotations

MAX_FIELDS = 25


def format_lap(milliseconds) -> str:
    """``96369`` -> ``1:36.369``; anything unusable becomes an en dash."""
    if not isinstance(milliseconds, int) or isinstance(milliseconds, bool) or milliseconds < 0:
        return "\u2013"
    minutes, rest = divmod(milliseconds, 60000)
    seconds, millis = divmod(rest, 1000)
    return f"{minutes}:{seconds:02d}.{millis:03d}"


def live_summary(live: dict) -> dict:
    """Return ``{title, description, fields}`` for a Discord embed."""
    title = "AC EVO server"
    if not live.get("running"):
        return {"title": title, "description": "Server is offline.", "fields": []}

    players = max(0, int(live.get("players") or 0))
    drivers = [driver for driver in (live.get("drivers") or []) if isinstance(driver, dict)]
    if not drivers:
        description = (
            "No drivers on track."
            if players == 0
            else f"{players} player(s) connected; driver details are still loading."
        )
    else:
        description = f"{players} player(s) connected."

    fields = []
    for driver in drivers[:MAX_FIELDS]:
        name = str(driver.get("name") or "Unknown driver")[:256]
        number = driver.get("number")
        label = f"{name} (#{number})" if number is not None else name
        parts = []
        if driver.get("car"):
            parts.append(str(driver["car"]))
        parts.append(f"{int(driver.get('laps') or 0)} laps")
        if driver.get("best_lap_ms") is not None:
            parts.append(f"best {format_lap(driver['best_lap_ms'])}")
        if driver.get("last_lap_ms") is not None:
            parts.append(f"last {format_lap(driver['last_lap_ms'])}")
        fields.append({"name": label, "value": " \u00b7 ".join(parts)[:1024], "inline": False})

    remaining = len(drivers) - MAX_FIELDS
    if remaining > 0:
        fields.append({"name": f"+{remaining} more drivers", "value": "Truncated to fit Discord.", "inline": False})

    return {"title": title, "description": description, "fields": fields}
