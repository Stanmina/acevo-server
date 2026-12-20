# Discord bot

Optional Discord front end for the AC EVO dashboard. It adds two slash commands:

| Command | Who | What it does |
| ------- | --- | ------------ |
| `/live` | everyone | Shows the players currently connected, with car, laps and best/last lap time. |
| `/change track:<track>` | administrators | Saves the selected track and restarts the server when it is running. |

Administrators are members with **Manage Server**, plus anyone holding the role in
`DISCORD_ADMIN_ROLE_ID` when that is set.

## Setup

The bot talks to the dashboard over its JSON API, so it can run on any machine that
can reach the dashboard port (default `8090`).

```bash
python3 -m venv .venv
.venv/bin/pip install -r discord_bot/requirements.txt
```

Create a Discord application at <https://discord.com/developers/applications>, add a
bot, and invite it with the `applications.commands` scope (and `bot` scope if you want
it to appear as a bot user). No privileged intents are needed.

Set the environment and run it:

```bash
export DISCORD_BOT_TOKEN=...
export DASHBOARD_URL=http://127.0.0.1:8090
export DASHBOARD_USER=admin
export DASHBOARD_PASSWORD=...
python3 -m discord_bot
```

## Environment variables

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `DISCORD_BOT_TOKEN` / `DISCORD_TOKEN` | - | Bot token (required). |
| `DASHBOARD_URL` / `ACEVO_DASHBOARD_URL` | `http://127.0.0.1:8090` | Dashboard base URL. |
| `DASHBOARD_USER` / `ACEVO_DASHBOARD_USER` | empty | Dashboard Basic Auth user. |
| `DASHBOARD_PASSWORD` / `ACEVO_DASHBOARD_PASSWORD` | empty | Dashboard Basic Auth password. |
| `DISCORD_ADMIN_ROLE_ID` | unset | Extra role allowed to run `/change`. |
| `DISCORD_GUILD_ID` | unset | Sync commands to one guild immediately instead of globally (global sync can take a while). |
| `DISCORD_ALLOW_TRACK_CHANGE_WITH_PLAYERS` | `false` | Allow `/change` while players are connected. |

## Track-change safety

The dashboard's live feed reports connected drivers, laps and lap times, but not
whether a driver is stopped or in the pit lane. `/change` therefore proceeds on its
own only when the server is stopped or empty. With players connected it refuses and
explains why; an administrator who accepts the risk can set
`DISCORD_ALLOW_TRACK_CHANGE_WITH_PLAYERS=true`.

## Tests

The bot's logic is covered by `tests/test_discord_bot.py`, which runs without
`discord.py` installed:

```bash
python3 -B -m unittest tests.test_discord_bot
```
