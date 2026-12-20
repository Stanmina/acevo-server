"""The discord.py layer: ``/live`` and ``/change`` slash commands.

Only this module imports ``discord``, so the rest of the package stays importable
(and testable) without the optional dependency installed.
"""

from __future__ import annotations

import asyncio

import discord
from discord import app_commands

from . import admin, change, formatting
from .config import Settings
from .dashboard import DashboardClient, DashboardError


async def _in_thread(func, *args):
    return await asyncio.to_thread(func, *args)


def _is_admin(interaction: discord.Interaction) -> bool:
    user = interaction.user
    roles = getattr(user, "roles", ())
    permissions = getattr(user, "guild_permissions", None)
    return admin.is_admin(
        manage_guild=bool(getattr(permissions, "manage_guild", False)),
        role_ids={role.id for role in roles},
        admin_role_id=interaction.client.settings.admin_role_id,
    )


def _embed(summary: dict) -> discord.Embed:
    embed = discord.Embed(title=summary["title"], description=summary["description"])
    for field in summary["fields"]:
        embed.add_field(name=field["name"], value=field["value"], inline=field["inline"])
    return embed


@app_commands.command(name="live", description="Show the players currently connected to the AC EVO server.")
async def live_command(interaction: discord.Interaction) -> None:
    bot = interaction.client
    await interaction.response.defer(thinking=True)
    try:
        live = await _in_thread(bot.dashboard.live)
    except DashboardError as exc:
        await interaction.followup.send(f"Could not read the live server state: {exc}")
        return
    await interaction.followup.send(embed=_embed(formatting.live_summary(live)))


async def track_autocomplete(interaction: discord.Interaction, current: str):
    bot = interaction.client
    try:
        metadata = await _in_thread(bot.dashboard.metadata)
    except DashboardError:
        return []
    tracks = change.filter_tracks(change.available_tracks(metadata), current)
    return [
        app_commands.Choice(name=str(track.get("display") or track["token"])[:100], value=str(track["token"]))
        for track in tracks
    ]


@app_commands.command(
    name="change",
    description="Change the server track and restart the server (administrators only).",
)
@app_commands.describe(track="Track to switch to")
@app_commands.autocomplete(track=track_autocomplete)
async def change_command(interaction: discord.Interaction, track: str) -> None:
    bot = interaction.client
    if not _is_admin(interaction):
        await interaction.response.send_message("Only server administrators can change the track.", ephemeral=True)
        return

    await interaction.response.defer(thinking=True)
    try:
        live = await _in_thread(bot.dashboard.live)
    except DashboardError as exc:
        await interaction.followup.send(f"Could not read the live server state: {exc}")
        return

    allowed, reason = change.can_change_track(
        live,
        allow_with_players=bot.settings.allow_change_with_players,
    )
    if not allowed:
        await interaction.followup.send(f"Track change blocked: {reason}")
        return

    try:
        config = await _in_thread(bot.dashboard.config)
        metadata = await _in_thread(bot.dashboard.metadata)
    except DashboardError as exc:
        await interaction.followup.send(f"Could not read the server configuration: {exc}")
        return

    form = config.get("form") or {}
    event_type = (form.get("event") or {}).get("type")
    entry = change.find_track(change.tracks_for_event(metadata, event_type), track)
    if entry is None:
        await interaction.followup.send("That track is not available for the current game mode.")
        return
    if change.track_token(form) == track:
        await interaction.followup.send("The server is already using that track.")
        return

    try:
        result = await _in_thread(bot.dashboard.apply, change.with_track(form, track))
    except DashboardError as exc:
        await interaction.followup.send(f"Track change failed: {exc}")
        return
    if not result.get("ok"):
        await interaction.followup.send(f"Track change failed: {result.get('error') or 'unknown error'}")
        return

    suffix = " The server was restarted." if result.get("restarted") else ""
    await interaction.followup.send(f"Track changed to **{entry.get('display') or track}**.{suffix}")


class AcevoBot(discord.Client):
    def __init__(self, settings: Settings, dashboard: DashboardClient):
        super().__init__(intents=discord.Intents.none())
        self.settings = settings
        self.dashboard = dashboard
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        self.tree.add_command(live_command)
        self.tree.add_command(change_command)
        if self.settings.guild_id:
            guild = discord.Object(id=self.settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()
