# Ticket Bot

A fully configurable Discord ticket support bot built with discord.py using Components v2 (buttons, modals, persistent views that survive restarts). Everything is driven from a JSON config, and every action is logged both to a Discord channel and to rotating daily log files.

## Features

- Config-driven ticket categories (add/remove/edit with no code changes)
- Per-category modal forms with custom questions (short or long, required or optional)
- Persistent buttons: Close, Claim/Unclaim, Add User, Remove User, Delete, Reopen
- Full logging to a dedicated channel plus daily log files in `logs/`
- Per-user open-ticket limit, support/admin role gating on staff actions
- `tickets.json` as a lightweight tracking database
- Fully customizable embed colors, panel text, and bot messages

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `config.example.json` to `config.json` and fill in your values:
   - `token` - your bot token
   - `guild_id` - your server ID
   - `log_channel_id` - channel where action logs are posted
   - `ticket_category_id` - category that new ticket channels are created under
   - `support_role_ids` / `admin_role_ids` - role IDs allowed to manage tickets
3. Run the bot:
   ```
   python ticket_bot.py
   ```

Required intents: Server Members and Message Content (enable them in the Discord Developer Portal).

## Commands

| Command | Access | Description |
| --- | --- | --- |
| `/panel` | Admin | Send the ticket panel to the current channel |
| `/stats` | Admin | Show ticket statistics |
| `/close` | Staff or opener | Close the current ticket |
| `/add` | Staff | Add a user to the current ticket |
| `/remove` | Staff | Remove a user from the current ticket |
| `/reload` | Admin | Hot-reload `config.json` without restarting |

## Command-line flags

- `--debug` - verbose logging
- `--log-dir PATH` - change the log directory (default `logs`)
- `--config PATH` - use a different config file (default `config.json`)

## Deploying (Railway / environment variables)

For hosted deploys, supply the token as an environment variable instead of a file. `DISCORD_TOKEN` and `DISCORD_GUILD_ID` override the values in `config.json`, so the token never has to live in a committed file. Set them in your host's dashboard (e.g. Railway Variables) and leave `config.json` for the non-secret settings.

## Notes

`config.json`, `tickets.json`, and `logs/` are gitignored so your token and runtime data stay out of the repo. Never paste your bot token into chats, issues, or commits. If it leaks, reset it in the Discord Developer Portal (Bot -> Reset Token).
