"""Logic of the optional Discord bot, tested without importing discord.py."""

import base64
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from discord_bot import admin, change, formatting
from discord_bot.config import Settings
from discord_bot.dashboard import DashboardClient, DashboardError


class SettingsTests(unittest.TestCase):
    def test_reads_prefixed_values_first_and_normalizes_the_url(self):
        settings = Settings.from_env(
            {
                "DISCORD_BOT_TOKEN": "token",
                "DASHBOARD_URL": "http://ignored:1/",
                "ACEVO_DASHBOARD_URL": "http://dash:8090/",
                "DASHBOARD_PASSWORD": "fallback",
                "ACEVO_DASHBOARD_PASSWORD": "secret",
                "DISCORD_ADMIN_ROLE_ID": "123",
                "DISCORD_ALLOW_TRACK_CHANGE_WITH_PLAYERS": "YES",
                "DISCORD_GUILD_ID": "456",
            }
        )
        self.assertEqual(settings.token, "token")
        self.assertEqual(settings.dashboard_url, "http://dash:8090")
        self.assertEqual(settings.dashboard_password, "secret")
        self.assertEqual(settings.admin_role_id, 123)
        self.assertTrue(settings.allow_change_with_players)
        self.assertEqual(settings.guild_id, 456)

    def test_accepts_the_short_token_name_and_defaults(self):
        settings = Settings.from_env({"DISCORD_TOKEN": "abc"})
        self.assertEqual(settings.token, "abc")
        self.assertEqual(settings.dashboard_url, "http://127.0.0.1:8090")
        self.assertIsNone(settings.admin_role_id)
        self.assertFalse(settings.allow_change_with_players)

    def test_ignores_invalid_ids_and_blank_values(self):
        settings = Settings.from_env({"DISCORD_ADMIN_ROLE_ID": "not-a-number", "DISCORD_GUILD_ID": ""})
        self.assertIsNone(settings.admin_role_id)
        self.assertIsNone(settings.guild_id)


class AdminTests(unittest.TestCase):
    def test_manage_guild_always_wins(self):
        self.assertTrue(admin.is_admin(manage_guild=True))

    def test_configured_role_grants_admin(self):
        self.assertTrue(admin.is_admin(role_ids={10, 99}, admin_role_id=99))
        self.assertFalse(admin.is_admin(role_ids={10}, admin_role_id=99))

    def test_no_role_config_means_no_role_admin(self):
        self.assertFalse(admin.is_admin(role_ids={99}, admin_role_id=None))


class ChangeGuardTests(unittest.TestCase):
    def test_allows_when_server_is_stopped(self):
        allowed, reason = change.can_change_track({"running": False, "players": 3})
        self.assertTrue(allowed)
        self.assertIn("stopped", reason)

    def test_allows_when_server_is_empty(self):
        allowed, reason = change.can_change_track({"running": True, "players": 0})
        self.assertTrue(allowed)
        self.assertIn("empty", reason)

    def test_refuses_with_players_because_pit_state_is_unknown(self):
        allowed, reason = change.can_change_track({"running": True, "players": 2})
        self.assertFalse(allowed)
        self.assertIn("2 players", reason)
        self.assertIn("pit lane", reason)

    def test_override_allows_with_players(self):
        allowed, reason = change.can_change_track({"running": True, "players": 1}, allow_with_players=True)
        self.assertTrue(allowed)
        self.assertIn("allowed", reason)

    def test_with_track_copies_and_replaces_only_the_track(self):
        form = {"event": {"track": "old", "type": "GameModeType_PRACTICE"}, "server": {"max_players": 20}}
        updated = change.with_track(form, "new")
        self.assertEqual(updated["event"]["track"], "new")
        self.assertEqual(updated["event"]["type"], "GameModeType_PRACTICE")
        self.assertEqual(updated["server"], {"max_players": 20})
        self.assertEqual(form["event"]["track"], "old")

    def test_with_track_rejects_blank_tokens(self):
        with self.assertRaises(ValueError):
            change.with_track({"event": {}}, "  ")


class TrackCatalogTests(unittest.TestCase):
    METADATA = {
        "tracks": {
            "practice": [
                {"token": "Spa", "display": "Spa GP", "track": "Spa", "layout": "GP"},
                {"token": "Nords", "display": "Nordschleife", "track": "Nordschleife", "layout": ""},
            ],
            "freeroam": [
                {"token": "Spa", "display": "Spa GP", "track": "Spa", "layout": "GP"},
                {"token": "Eifel", "display": "Eifel", "track": "Eifel", "layout": ""},
            ],
        }
    }

    def test_available_tracks_dedupes_and_sorts(self):
        tokens = [track["token"] for track in change.available_tracks(self.METADATA)]
        self.assertEqual(tokens, ["Eifel", "Nords", "Spa"])

    def test_tracks_for_event_uses_the_game_mode_catalog(self):
        tokens = [track["token"] for track in change.tracks_for_event(self.METADATA, "GameModeType_PRACTICE")]
        self.assertEqual(tokens, ["Spa", "Nords"])

    def test_tracks_for_event_falls_back_to_all_tracks(self):
        tokens = [track["token"] for track in change.tracks_for_event(self.METADATA, "unknown")]
        self.assertEqual(tokens, ["Eifel", "Nords", "Spa"])

    def test_filter_matches_display_and_respects_the_limit(self):
        tracks = change.available_tracks(self.METADATA)
        self.assertEqual([track["token"] for track in change.filter_tracks(tracks, "spa")], ["Spa"])
        self.assertEqual(len(change.filter_tracks(tracks, "", limit=2)), 2)

    def test_find_track(self):
        tracks = change.available_tracks(self.METADATA)
        self.assertEqual(change.find_track(tracks, "Eifel")["display"], "Eifel")
        self.assertIsNone(change.find_track(tracks, "missing"))


class FormattingTests(unittest.TestCase):
    def test_lap_times(self):
        self.assertEqual(formatting.format_lap(96369), "1:36.369")
        self.assertEqual(formatting.format_lap(0), "0:00.000")
        self.assertEqual(formatting.format_lap(None), "\u2013")
        self.assertEqual(formatting.format_lap(-1), "\u2013")

    def test_offline_summary(self):
        summary = formatting.live_summary({"running": False})
        self.assertEqual(summary["description"], "Server is offline.")
        self.assertEqual(summary["fields"], [])

    def test_empty_summary(self):
        summary = formatting.live_summary({"running": True, "players": 0, "drivers": []})
        self.assertEqual(summary["description"], "No drivers on track.")

    def test_driver_summary(self):
        summary = formatting.live_summary(
            {
                "running": True,
                "players": 1,
                "drivers": [
                    {
                        "name": "Max Bearman",
                        "number": 20,
                        "car": "ks_maserati_mc20_gt2",
                        "laps": 2,
                        "best_lap_ms": 96369,
                        "last_lap_ms": 98500,
                    }
                ],
            }
        )
        self.assertEqual(summary["description"], "1 player(s) connected.")
        field = summary["fields"][0]
        self.assertEqual(field["name"], "Max Bearman (#20)")
        self.assertIn("best 1:36.369", field["value"])
        self.assertIn("last 1:38.500", field["value"])

    def test_truncates_long_driver_lists(self):
        drivers = [{"name": f"Driver {i}"} for i in range(30)]
        summary = formatting.live_summary({"running": True, "players": 30, "drivers": drivers})
        self.assertEqual(len(summary["fields"]), formatting.MAX_FIELDS + 1)
        self.assertEqual(summary["fields"][-1]["name"], "+5 more drivers")


class _Response:
    def __init__(self, payload, raw=False):
        self._data = payload if raw else json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


class DashboardClientTests(unittest.TestCase):
    def setUp(self):
        self.client = DashboardClient("http://dash:8090/", "admin", "secret")

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_get_sends_basic_auth_and_parses_json(self, urlopen):
        urlopen.return_value = _Response({"form": {"event": {"track": "Spa"}}})
        result = self.client.config()
        self.assertEqual(result["form"]["event"]["track"], "Spa")
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "http://dash:8090/api/config")
        expected = "Basic " + base64.b64encode(b"admin:secret").decode("ascii")
        self.assertEqual(request.get_header("Authorization"), expected)

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_apply_posts_the_form_as_json(self, urlopen):
        urlopen.return_value = _Response({"ok": True, "restarted": True})
        form = {"event": {"track": "Spa"}}
        self.assertEqual(self.client.apply(form), {"ok": True, "restarted": True})
        request = urlopen.call_args[0][0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, "http://dash:8090/api/server/apply")
        self.assertEqual(json.loads(request.data), {"form": form})
        self.assertEqual(request.get_header("Content-type"), "application/json")

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_no_auth_header_without_a_password(self, urlopen):
        urlopen.return_value = _Response({})
        DashboardClient("http://dash:8090", "admin", "").live()
        request = urlopen.call_args[0][0]
        self.assertIsNone(request.get_header("Authorization"))

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_http_error_surfaces_the_dashboard_message(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            "http://dash:8090/api/server/apply",
            409,
            "Conflict",
            {},
            io.BytesIO(b'{"error": "server busy"}'),
        )
        with self.assertRaises(DashboardError) as caught:
            self.client.apply({})
        self.assertEqual(str(caught.exception), "server busy")
        self.assertEqual(caught.exception.status, 409)

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_unreachable_dashboard_is_a_clear_error(self, urlopen):
        urlopen.side_effect = urllib.error.URLError("connection refused")
        with self.assertRaises(DashboardError) as caught:
            self.client.live()
        self.assertIn("cannot reach dashboard", str(caught.exception))
        self.assertIn("connection refused", str(caught.exception))

    @patch("discord_bot.dashboard.urllib.request.urlopen")
    def test_invalid_json_is_a_clear_error(self, urlopen):
        urlopen.return_value = _Response(b"not json", raw=True)
        with self.assertRaises(DashboardError) as caught:
            self.client.live()
        self.assertIn("invalid JSON", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
