"""Optional Discord bot for the AC EVO dashboard API.

The package core (config, dashboard client, track-change logic, formatting) uses only
the standard library. :mod:`discord_bot.bot` needs ``discord.py`` and is imported only
when the bot actually runs.
"""
