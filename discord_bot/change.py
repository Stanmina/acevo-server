"""Track-change rules shared by the Discord command and its tests.

The live feed reports who is connected, laps and pit *capacity*, but not whether a
driver is stopped or sitting in the pit lane. A track change therefore only proceeds
automatically when the server is stopped or empty; an administrator can explicitly
allow it while players are connected.
"""

from __future__ import annotations

import copy

EVENT_CATALOGS = {
    "GameModeType_PRACTICE": "practice",
    "GameModeType_RACE_WEEKEND": "race_weekend",
    "GameModeType_FREEROAM": "freeroam",
}


def _players(count: int) -> str:
    return f"{count} player" if count == 1 else f"{count} players"


def can_change_track(live: dict, *, allow_with_players: bool = False) -> tuple[bool, str]:
    """Return ``(allowed, reason)`` for changing the track right now."""
    if not live.get("running"):
        return True, "The server is stopped, so the new track takes effect at the next start."
    players = max(0, int(live.get("players") or 0))
    if players == 0:
        return True, "The server is empty."
    if allow_with_players:
        return True, f"{_players(players)} connected; an administrator allowed the change."
    return False, (
        f"{_players(players)} connected. The live feed cannot tell whether everyone is stopped "
        "or in the pit lane, so wait until the server is empty (or set "
        "DISCORD_ALLOW_TRACK_CHANGE_WITH_PLAYERS=true to override)."
    )


def track_token(form: dict) -> str:
    event = form.get("event") if isinstance(form, dict) else None
    return str(event.get("track") or "") if isinstance(event, dict) else ""


def with_track(form: dict, token: str) -> dict:
    """Return a deep copy of ``form`` with the selected track replaced."""
    token = str(token or "").strip()
    if not token:
        raise ValueError("track is required")
    updated = copy.deepcopy(form)
    event = updated.setdefault("event", {})
    if not isinstance(event, dict):
        raise ValueError("form event is not an object")
    event["track"] = token
    return updated


def available_tracks(metadata: dict) -> list[dict]:
    """Flatten the track catalogs, keeping the first entry per token."""
    seen: set[str] = set()
    tracks: list[dict] = []
    for group in (metadata.get("tracks") or {}).values():
        if not isinstance(group, list):
            continue
        for track in group:
            if not isinstance(track, dict):
                continue
            token = str(track.get("token") or "")
            if token and token not in seen:
                seen.add(token)
                tracks.append(track)
    tracks.sort(key=lambda item: (str(item.get("track") or "").casefold(), str(item.get("layout") or "").casefold()))
    return tracks


def tracks_for_event(metadata: dict, event_type: str | None) -> list[dict]:
    """Tracks valid for the configured game mode, falling back to every track."""
    key = EVENT_CATALOGS.get(str(event_type or ""))
    groups = metadata.get("tracks") or {}
    if key and isinstance(groups.get(key), list):
        return [track for track in groups[key] if isinstance(track, dict)]
    return available_tracks(metadata)


def find_track(tracks: list[dict], token: str) -> dict | None:
    wanted = str(token or "").strip()
    for track in tracks:
        if str(track.get("token") or "") == wanted:
            return track
    return None


def filter_tracks(tracks: list[dict], query: str, limit: int = 25) -> list[dict]:
    """Case-insensitive substring match over the display name, layout and token."""
    needle = str(query or "").strip().casefold()
    matches = []
    for track in tracks:
        haystack = " ".join(
            str(track.get(key) or "") for key in ("display", "track", "layout", "event_name", "token")
        ).casefold()
        if not needle or needle in haystack:
            matches.append(track)
        if len(matches) >= limit:
            break
    return matches
