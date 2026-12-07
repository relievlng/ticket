# ticket_bot.py
# Full Components v2 Ticket Bot
# Config-driven, fully logged, production-grade

import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import sys
import logging
import asyncio
from datetime import datetime
from pathlib import Path
import argparse

# -----------------------------------------------
# CONFIG LOADER
# -----------------------------------------------

DEFAULT_CONFIG = {
    "token": "YOUR_BOT_TOKEN_HERE",
    "guild_id": 0,
    "log_channel_id": 0,
    "ticket_category_id": 0,
    "support_role_ids": [],
    "admin_role_ids": [],
    "transcript_channel_id": 0,
    "max_tickets_per_user": 3,
    "auto_close_hours": 48,
    "ticket_prefix": "ticket",
    "embed_color": "#5865F2",
    "embed_color_success": "#57F287",
    "embed_color_error": "#ED4245",
    "embed_color_warning": "#FEE75C",
    "panel": {
        "title": "Support Center",
        "description": "Need help? Click a button below to open a ticket.",
        "thumbnail_url": "",
        "footer_text": "Support System v2"
    },
    "ticket_categories": [
        {
            "id": "general",
            "label": "General Support",
            "emoji": "\U0001F4AC",
            "description": "General questions and help",
            "style": "primary",
            "modal_title": "General Support Ticket",
            "questions": [
                {"id": "issue", "label": "Describe your issue", "placeholder": "What do you need help with?", "required": True, "long": True},
                {"id": "priority", "label": "Priority (low/medium/high)", "placeholder": "How urgent is this?", "required": False, "long": False}
            ],
            "ping_roles": True,
            "ticket_message": "Thanks for reaching out! A staff member will assist you shortly."
        },
        {
            "id": "billing",
            "label": "Billing",
            "emoji": "\U0001F4B3",
            "description": "Payment and billing issues",
            "style": "success",
            "modal_title": "Billing Ticket",
            "questions": [
                {"id": "order_id", "label": "Order ID / Transaction ID", "placeholder": "e.g. CH_xxxx or INV-001", "required": True, "long": False},
                {"id": "issue", "label": "Describe the billing issue", "placeholder": "What went wrong with your order?", "required": True, "long": True}
            ],
            "ping_roles": True,
            "ticket_message": "Billing support has been notified. Please wait while we review your case."
        },
        {
            "id": "report",
            "label": "Report a User",
            "emoji": "\U0001F6A8",
            "description": "Report a rule-breaking user",
            "style": "danger",
            "modal_title": "User Report",
            "questions": [
                {"id": "user", "label": "Username / ID of reported user", "placeholder": "e.g. username#0000 or 123456789", "required": True, "long": False},
                {"id": "reason", "label": "Reason for report", "placeholder": "What did they do?", "required": True, "long": True},
                {"id": "evidence", "label": "Evidence (links/screenshots if any)", "placeholder": "Paste any image links or info", "required": False, "long": False}
            ],
            "ping_roles": False,
            "ticket_message": "Your report has been received and will be reviewed privately."
        }
    ],
    "messages": {
        "ticket_opened": "✅ Your ticket has been created: {channel}",
        "ticket_closed": "\U0001F512 Ticket closed by {user}.",
        "ticket_deleted": "\U0001F5D1️ Ticket deleted by {user}.",
        "ticket_claimed": "\U0001F64B Ticket claimed by {user}.",
        "ticket_unclaimed": "↩️ Ticket unclaimed by {user}.",
        "ticket_added_user": "➕ {added_user} was added to this ticket by {user}.",
        "ticket_removed_user": "➖ {removed_user} was removed from this ticket by {user}.",
        "max_tickets": "❌ You already have the maximum number of open tickets ({max}).",
        "no_permission": "❌ You don't have permission to do that.",
        "already_closed": "❌ This ticket is already closed."
    }
}

CONFIG_PATH = Path("config.json")
TICKETS_DB_PATH = Path("tickets.json")


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        with open(CONFIG_PATH, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        print(f"[CONFIG] Created default config at {CONFIG_PATH}. Fill in your token and IDs, then restart.")
        sys.exit(0)
    with open(CONFIG_PATH) as f:
        return json.load(f)


def load_tickets_db() -> dict:
    if not TICKETS_DB_PATH.exists():
        return {}
    with open(TICKETS_DB_PATH) as f:
        return json.load(f)


def save_tickets_db(db: dict):
    with open(TICKETS_DB_PATH, "w") as f:
        json.dump(db, f, indent=2)


# -----------------------------------------------
# LOGGING SETUP
# -----------------------------------------------

def setup_logging(log_dir: str = "logs", debug: bool = False) -> logging.Logger:
    Path(log_dir).mkdir(exist_ok=True)
    today = datetime.utcnow().strftime("%Y-%m-%d")
    log_file = Path(log_dir) / f"ticket_bot_{today}.log"

    fmt = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(fmt)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    discord_logger = logging.getLogger("discord")
    discord_logger.setLevel(logging.WARNING)

    return logging.getLogger("ticket_bot")


# -----------------------------------------------
# HELPERS
# -----------------------------------------------

def hex_to_color(hex_str: str) -> discord.Color:
    try:
        return discord.Color(int(hex_str.lstrip("#"), 16))
    except Exception:
        return discord.Color.blurple()


def get_category_config(config: dict, category_id: str):
    for cat in config.get("ticket_categories", []):
        if cat["id"] == category_id:
            return cat
    return None


def style_str_to_enum(style: str) -> discord.ButtonStyle:
    return {
        "primary": discord.ButtonStyle.primary,
        "secondary": discord.ButtonStyle.secondary,
        "success": discord.ButtonStyle.success,
        "danger": discord.ButtonStyle.danger,
    }.get(style.lower(), discord.ButtonStyle.primary)


async def send_log(bot: commands.Bot, config: dict, log: logging.Logger, embed: discord.Embed):
    ch_id = config.get("log_channel_id", 0)
    if not ch_id:
        return
    try:
        ch = bot.get_channel(ch_id)
        if ch:
            await ch.send(embed=embed)
    except Exception as e:
        log.error(f"Failed to send log embed: {e}")


def build_log_embed(title: str, fields: list, color: discord.Color, footer: str = "") -> discord.Embed:
    embed = discord.Embed(
        title=title,
        color=color,
        timestamp=datetime.utcnow()
    )
    for name, value, inline in fields:
        embed.add_field(name=name, value=str(value), inline=inline)
    if footer:
        embed.set_footer(text=footer)
    return embed


# -----------------------------------------------
# MODALS
# -----------------------------------------------

def build_ticket_modal(category: dict, bot_ref, config: dict, log: logging.Logger):
    """Dynamically build a modal from category config."""

    class DynamicTicketModal(discord.ui.Modal, title=category["modal_title"]):
        def __init__(self):
            super().__init__()
            self._category = category
            self._answers = {}
            for q in category.get("questions", []):
                item = discord.ui.TextInput(
                    label=q["label"][:45],
                    placeholder=q.get("placeholder", "")[:100],
                    required=q.get("required", True),
                    style=discord.TextStyle.long if q.get("long") else discord.TextStyle.short,
                    custom_id=q["id"],
                    max_length=1000
                )
                self.add_item(item)

        async def on_submit(self, interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            guild = interaction.guild
            cat_id = self._category["id"]
            opener = interaction.user

            tickets_db = load_tickets_db()
            user_tickets = [
                t for t in tickets_db.values()
                if str(t.get("opener_id")) == str(opener.id) and t.get("status") == "open"
            ]
            max_t = config.get("max_tickets_per_user", 3)
            if len(user_tickets) >= max_t:
                msg = config["messages"]["max_tickets"].format(max=max_t)
                await interaction.followup.send(msg, ephemeral=True)
                return

            ticket_prefix = config.get("ticket_prefix", "ticket")
            ticket_num = len(tickets_db) + 1
            channel_name = f"{ticket_prefix}-{cat_id}-{ticket_num:04d}"

            overwrites = {
                guild.default_role: discord.PermissionOverwrite(read_messages=False),
                opener: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True, embed_links=True),
                guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True, manage_messages=True)
            }
            for rid in config.get("support_role_ids", []):
                role = guild.get_role(rid)
                if role:
                    overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
            for rid in config.get("admin_role_ids", []):
                role = guild.get_role(rid)
                if role:
                    overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)

            category_obj = guild.get_channel(config.get("ticket_category_id", 0))
            ch = await guild.create_text_channel(
                name=channel_name,
                category=category_obj,
                overwrites=overwrites,
                topic=f"Ticket #{ticket_num} | {cat_id} | Opened by {opener} ({opener.id})"
            )

            answers = {item.custom_id: item.value for item in self.children}
            tickets_db[str(ch.id)] = {
                "ticket_num": ticket_num,
                "channel_id": ch.id,
                "guild_id": guild.id,
                "opener_id": opener.id,
                "opener_name": str(opener),
                "category": cat_id,
                "status": "open",
                "claimed_by": None,
                "opened_at": datetime.utcnow().isoformat(),
                "closed_at": None,
                "answers": answers
            }
            save_tickets_db(tickets_db)

            embed_color = hex_to_color(config["embed_color"])
            panel_cfg = config.get("panel", {})

            embed = discord.Embed(
                title=f"{self._category['emoji']} {self._category['label']} - Ticket #{ticket_num:04d}",
                description=self._category.get("ticket_message", "Support is on the way."),
                color=embed_color,
                timestamp=datetime.utcnow()
            )
            embed.add_field(name="Opened By", value=opener.mention, inline=True)
            embed.add_field(name="Category", value=self._category["label"], inline=True)
            embed.add_field(name="Status", value="\U0001F7E2 Open", inline=True)
            embed.add_field(name="​", value="**Submitted Information**", inline=False)

            for q in self._category.get("questions", []):
                val = answers.get(q["id"], "*Not provided*")
                embed.add_field(name=q["label"], value=val[:1024] if val else "*Not provided*", inline=False)

            embed.set_footer(text=panel_cfg.get("footer_text", "Support System v2"))

            ping_str = ""
            if self._category.get("ping_roles"):
                mentions = []
                for rid in config.get("support_role_ids", []):
                    role = guild.get_role(rid)
                    if role:
                        mentions.append(role.mention)
                if mentions:
                    ping_str = " ".join(mentions)

            view = TicketControlView(config=config, log=log, bot_ref=bot_ref)

            await ch.send(content=ping_str if ping_str else None, embed=embed, view=view)

            msg = config["messages"]["ticket_opened"].format(channel=ch.mention)
            await interaction.followup.send(msg, ephemeral=True)

            log.info(f"Ticket #{ticket_num} opened by {opener} ({opener.id}) in #{ch.name}")
            log_embed = build_log_embed(
                title="\U0001F3AB Ticket Opened",
                fields=[
                    ("Ticket", f"[#{ticket_num:04d}]({ch.jump_url})", True),
                    ("Category", self._category["label"], True),
                    ("Opened By", f"{opener.mention} (`{opener.id}`)", True),
                ],
                color=hex_to_color(config["embed_color_success"]),
                footer=panel_cfg.get("footer_text", "")
            )
            await send_log(bot_ref, config, log, log_embed)

        async def on_error(self, interaction: discord.Interaction, error: Exception):
            log.error(f"Modal error: {error}", exc_info=True)
            try:
                await interaction.followup.send("❌ An error occurred. Please try again.", ephemeral=True)
            except Exception:
                pass

    return DynamicTicketModal


# -----------------------------------------------
# COMPONENTS V2: TICKET CONTROL VIEW
# -----------------------------------------------

class TicketControlView(discord.ui.View):
    """The main control bar inside a ticket. Components v2 layout."""

    def __init__(self, config: dict, log: logging.Logger, bot_ref: commands.Bot):
        super().__init__(timeout=None)
        self.config = config
        self.log = log
        self.bot = bot_ref

    def _has_support(self, member: discord.Member) -> bool:
        allowed_ids = set(self.config.get("support_role_ids", []) + self.config.get("admin_role_ids", []))
        return any(r.id in allowed_ids for r in member.roles) or member.guild_permissions.administrator

    @discord.ui.button(label="Close Ticket", style=discord.ButtonStyle.danger, emoji="\U0001F512", custom_id="ticket:close", row=0)
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)

        if not entry:
            await interaction.response.send_message("❌ This channel is not a tracked ticket.", ephemeral=True)
            return

        if entry["status"] == "closed":
            await interaction.response.send_message(self.config["messages"]["already_closed"], ephemeral=True)
            return

        is_opener = interaction.user.id == entry["opener_id"]
        is_staff = self._has_support(interaction.user)

        if not is_opener and not is_staff:
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        await interaction.response.send_modal(CloseConfirmModal(config=self.config, log=self.log, bot_ref=self.bot, entry=entry, tid=tid))

    @discord.ui.button(label="Claim", style=discord.ButtonStyle.success, emoji="\U0001F64B", custom_id="ticket:claim", row=0)
    async def claim_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)
        if not entry:
            await interaction.response.send_message("❌ Not a tracked ticket.", ephemeral=True)
            return

        if entry["claimed_by"] and entry["claimed_by"] == interaction.user.id:
            entry["claimed_by"] = None
            save_tickets_db(db)
            msg = self.config["messages"]["ticket_unclaimed"].format(user=interaction.user.mention)
            embed = discord.Embed(description=msg, color=hex_to_color(self.config["embed_color_warning"]))
            await interaction.response.send_message(embed=embed)
            button.label = "Claim"
            self.log.info(f"Ticket {entry['ticket_num']} unclaimed by {interaction.user}")
        else:
            entry["claimed_by"] = interaction.user.id
            save_tickets_db(db)
            msg = self.config["messages"]["ticket_claimed"].format(user=interaction.user.mention)
            embed = discord.Embed(description=msg, color=hex_to_color(self.config["embed_color_success"]))
            embed.add_field(name="Claimed By", value=interaction.user.mention, inline=True)
            await interaction.response.send_message(embed=embed)
            button.label = "Unclaim"
            self.log.info(f"Ticket {entry['ticket_num']} claimed by {interaction.user}")

        log_embed = build_log_embed(
            title="\U0001F64B Ticket Claim Update",
            fields=[
                ("Ticket", f"#{entry['ticket_num']:04d}", True),
                ("Staff", interaction.user.mention, True),
                ("Action", "Claimed" if entry["claimed_by"] else "Unclaimed", True),
            ],
            color=hex_to_color(self.config["embed_color"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)

    @discord.ui.button(label="Add User", style=discord.ButtonStyle.secondary, emoji="➕", custom_id="ticket:add_user", row=0)
    async def add_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return
        await interaction.response.send_modal(AddRemoveUserModal(action="add", config=self.config, log=self.log, bot_ref=self.bot))

    @discord.ui.button(label="Remove User", style=discord.ButtonStyle.secondary, emoji="➖", custom_id="ticket:remove_user", row=0)
    async def remove_user(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return
        await interaction.response.send_modal(AddRemoveUserModal(action="remove", config=self.config, log=self.log, bot_ref=self.bot))

    @discord.ui.button(label="Delete Ticket", style=discord.ButtonStyle.danger, emoji="\U0001F5D1️", custom_id="ticket:delete", row=1)
    async def delete_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)
        if not entry:
            await interaction.response.send_message("❌ Not a tracked ticket.", ephemeral=True)
            return

        await interaction.response.send_message("\U0001F5D1️ Deleting ticket in 5 seconds...", ephemeral=False)
        self.log.info(f"Ticket #{entry['ticket_num']} deleted by {interaction.user}")

        log_embed = build_log_embed(
            title="\U0001F5D1️ Ticket Deleted",
            fields=[
                ("Ticket", f"#{entry['ticket_num']:04d}", True),
                ("Category", entry["category"], True),
                ("Deleted By", f"{interaction.user.mention}", True),
                ("Original Opener", f"<@{entry['opener_id']}>", True),
            ],
            color=hex_to_color(self.config["embed_color_error"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)

        entry["status"] = "deleted"
        save_tickets_db(db)
        await asyncio.sleep(5)
        try:
            await interaction.channel.delete(reason=f"Ticket deleted by {interaction.user}")
        except Exception as e:
            self.log.error(f"Failed to delete ticket channel: {e}")


# -----------------------------------------------
# COMPONENTS V2: CLOSE CONFIRM MODAL
# -----------------------------------------------

class CloseConfirmModal(discord.ui.Modal, title="Close Ticket"):
    reason = discord.ui.TextInput(
        label="Reason for closing",
        placeholder="e.g. Issue resolved, No response, etc.",
        required=False,
        style=discord.TextStyle.short,
        max_length=200
    )

    def __init__(self, config: dict, log: logging.Logger, bot_ref: commands.Bot, entry: dict, tid: str):
        super().__init__()
        self.config = config
        self.log = log
        self.bot = bot_ref
        self.entry = entry
        self.tid = tid

    async def on_submit(self, interaction: discord.Interaction):
        db = load_tickets_db()
        entry = db.get(self.tid)
        if not entry:
            await interaction.response.send_message("❌ Ticket not found.", ephemeral=True)
            return

        reason_val = self.reason.value or "No reason provided"
        entry["status"] = "closed"
        entry["closed_at"] = datetime.utcnow().isoformat()
        entry["close_reason"] = reason_val
        save_tickets_db(db)

        opener = interaction.guild.get_member(entry["opener_id"])
        if opener:
            try:
                await interaction.channel.set_permissions(opener, read_messages=True, send_messages=False)
            except Exception:
                pass

        msg = self.config["messages"]["ticket_closed"].format(user=interaction.user.mention)
        embed = discord.Embed(
            title="\U0001F512 Ticket Closed",
            description=msg,
            color=hex_to_color(self.config["embed_color_error"]),
            timestamp=datetime.utcnow()
        )
        embed.add_field(name="Reason", value=reason_val, inline=False)
        embed.add_field(name="Ticket #", value=f"#{entry['ticket_num']:04d}", inline=True)
        embed.add_field(name="Closed By", value=interaction.user.mention, inline=True)

        view = ClosedTicketView(config=self.config, log=self.log, bot_ref=self.bot)
        await interaction.response.send_message(embed=embed, view=view)

        self.log.info(f"Ticket #{entry['ticket_num']} closed by {interaction.user}. Reason: {reason_val}")

        log_embed = build_log_embed(
            title="\U0001F512 Ticket Closed",
            fields=[
                ("Ticket", f"#{entry['ticket_num']:04d}", True),
                ("Category", entry["category"], True),
                ("Closed By", f"{interaction.user.mention}", True),
                ("Opener", f"<@{entry['opener_id']}>", True),
                ("Reason", reason_val, False),
            ],
            color=hex_to_color(self.config["embed_color_error"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)


# -----------------------------------------------
# COMPONENTS V2: CLOSED TICKET VIEW
# -----------------------------------------------

class ClosedTicketView(discord.ui.View):
    def __init__(self, config: dict, log: logging.Logger, bot_ref: commands.Bot):
        super().__init__(timeout=None)
        self.config = config
        self.log = log
        self.bot = bot_ref

    def _has_support(self, member: discord.Member) -> bool:
        allowed_ids = set(self.config.get("support_role_ids", []) + self.config.get("admin_role_ids", []))
        return any(r.id in allowed_ids for r in member.roles) or member.guild_permissions.administrator

    @discord.ui.button(label="Reopen", style=discord.ButtonStyle.success, emoji="\U0001F513", custom_id="ticket:reopen")
    async def reopen(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)
        if not entry:
            await interaction.response.send_message("❌ Not tracked.", ephemeral=True)
            return

        entry["status"] = "open"
        entry["closed_at"] = None
        save_tickets_db(db)

        opener = interaction.guild.get_member(entry["opener_id"])
        if opener:
            try:
                await interaction.channel.set_permissions(opener, read_messages=True, send_messages=True)
            except Exception:
                pass

        embed = discord.Embed(
            description=f"\U0001F513 Ticket reopened by {interaction.user.mention}",
            color=hex_to_color(self.config["embed_color_success"]),
            timestamp=datetime.utcnow()
        )
        await interaction.response.send_message(embed=embed)
        self.log.info(f"Ticket #{entry['ticket_num']} reopened by {interaction.user}")

        log_embed = build_log_embed(
            title="\U0001F513 Ticket Reopened",
            fields=[
                ("Ticket", f"#{entry['ticket_num']:04d}", True),
                ("Reopened By", interaction.user.mention, True),
            ],
            color=hex_to_color(self.config["embed_color_success"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)

    @discord.ui.button(label="Delete", style=discord.ButtonStyle.danger, emoji="\U0001F5D1️", custom_id="ticket:delete_closed")
    async def delete_closed(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._has_support(interaction.user):
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)

        await interaction.response.send_message("\U0001F5D1️ Deleting in 5 seconds...", ephemeral=False)

        log_embed = build_log_embed(
            title="\U0001F5D1️ Closed Ticket Deleted",
            fields=[
                ("Ticket", f"#{entry['ticket_num']:04d}" if entry else tid, True),
                ("Deleted By", interaction.user.mention, True),
            ],
            color=hex_to_color(self.config["embed_color_error"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)

        if entry:
            entry["status"] = "deleted"
            save_tickets_db(db)

        await asyncio.sleep(5)
        try:
            await interaction.channel.delete(reason=f"Deleted by {interaction.user}")
        except Exception as e:
            self.log.error(f"Failed to delete channel: {e}")


# -----------------------------------------------
# ADD / REMOVE USER MODAL
# -----------------------------------------------

class AddRemoveUserModal(discord.ui.Modal):
    user_id_input = discord.ui.TextInput(
        label="User ID",
        placeholder="Enter the user's Discord ID",
        required=True,
        style=discord.TextStyle.short,
        max_length=20
    )

    def __init__(self, action: str, config: dict, log: logging.Logger, bot_ref: commands.Bot):
        super().__init__(title=f"{'Add' if action == 'add' else 'Remove'} User")
        self.action = action
        self.config = config
        self.log = log
        self.bot = bot_ref

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.user_id_input.value.strip()
        try:
            uid = int(raw)
        except ValueError:
            await interaction.response.send_message("❌ Invalid user ID.", ephemeral=True)
            return

        member = interaction.guild.get_member(uid)
        if not member:
            try:
                member = await interaction.guild.fetch_member(uid)
            except Exception:
                await interaction.response.send_message("❌ Member not found in this server.", ephemeral=True)
                return

        if self.action == "add":
            await interaction.channel.set_permissions(member, read_messages=True, send_messages=True)
            msg = self.config["messages"]["ticket_added_user"].format(added_user=member.mention, user=interaction.user.mention)
        else:
            await interaction.channel.set_permissions(member, overwrite=None)
            msg = self.config["messages"]["ticket_removed_user"].format(removed_user=member.mention, user=interaction.user.mention)

        embed = discord.Embed(description=msg, color=hex_to_color(self.config["embed_color"]))
        await interaction.response.send_message(embed=embed)

        self.log.info(f"{'Added' if self.action == 'add' else 'Removed'} {member} on ticket {interaction.channel.name}")

        log_embed = build_log_embed(
            title=f"User {'Added to' if self.action == 'add' else 'Removed from'} Ticket",
            fields=[
                ("Ticket", interaction.channel.name, True),
                ("User", f"{member.mention} (`{member.id}`)", True),
                ("By", interaction.user.mention, True),
            ],
            color=hex_to_color(self.config["embed_color"])
        )
        await send_log(self.bot, self.config, self.log, log_embed)


# -----------------------------------------------
# TICKET PANEL VIEW (the /panel command view)
# -----------------------------------------------

def build_panel_view(config: dict, log: logging.Logger, bot_ref: commands.Bot):
    class TicketPanelView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=None)
            for cat in config.get("ticket_categories", []):
                btn = discord.ui.Button(
                    label=cat["label"],
                    emoji=cat.get("emoji"),
                    style=style_str_to_enum(cat.get("style", "primary")),
                    custom_id=f"panel:open:{cat['id']}"
                )

                async def callback(interaction: discord.Interaction, _cat=cat):
                    ModalClass = build_ticket_modal(_cat, bot_ref, config, log)
                    await interaction.response.send_modal(ModalClass())

                btn.callback = callback
                self.add_item(btn)

    return TicketPanelView


# -----------------------------------------------
# BOT SETUP
# -----------------------------------------------

class TicketBot(commands.Bot):
    def __init__(self, config: dict, log: logging.Logger):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.cfg = config
        self.log = log

    async def setup_hook(self):
        PanelViewClass = build_panel_view(self.cfg, self.log, self)
        self.add_view(PanelViewClass())
        self.add_view(TicketControlView(config=self.cfg, log=self.log, bot_ref=self))
        self.add_view(ClosedTicketView(config=self.cfg, log=self.log, bot_ref=self))

        await self.tree.sync(guild=discord.Object(id=self.cfg["guild_id"]))
        self.log.info("Command tree synced.")

    async def on_ready(self):
        self.log.info(f"Logged in as {self.user} ({self.user.id})")
        self.log.info(f"Serving guild ID: {self.cfg['guild_id']}")
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name=f"tickets | {self.cfg['panel']['title']}"
            )
        )


# -----------------------------------------------
# SLASH COMMANDS
# -----------------------------------------------

def register_commands(bot: TicketBot):
    guild_obj = discord.Object(id=bot.cfg["guild_id"])

    def is_admin():
        async def predicate(interaction: discord.Interaction) -> bool:
            admin_ids = set(bot.cfg.get("admin_role_ids", []))
            has_role = any(r.id in admin_ids for r in interaction.user.roles)
            return has_role or interaction.user.guild_permissions.administrator
        return app_commands.check(predicate)

    @bot.tree.command(name="panel", description="Send the ticket panel to this channel.", guild=guild_obj)
    @is_admin()
    async def cmd_panel(interaction: discord.Interaction):
        panel_cfg = bot.cfg.get("panel", {})
        embed = discord.Embed(
            title=panel_cfg.get("title", "Support Center"),
            description=panel_cfg.get("description", "Click a button below to open a ticket."),
            color=hex_to_color(bot.cfg["embed_color"]),
            timestamp=datetime.utcnow()
        )
        thumb = panel_cfg.get("thumbnail_url", "")
        if thumb:
            embed.set_thumbnail(url=thumb)
        embed.set_footer(text=panel_cfg.get("footer_text", "Support System v2"))

        PanelViewClass = build_panel_view(bot.cfg, bot.log, bot)
        view = PanelViewClass()
        await interaction.channel.send(embed=embed, view=view)
        await interaction.response.send_message("✅ Panel sent.", ephemeral=True)
        bot.log.info(f"/panel used by {interaction.user} in #{interaction.channel.name}")

    @bot.tree.command(name="stats", description="Show ticket statistics for the server.", guild=guild_obj)
    @is_admin()
    async def cmd_stats(interaction: discord.Interaction):
        db = load_tickets_db()
        total = len(db)
        open_t = sum(1 for t in db.values() if t.get("status") == "open")
        closed_t = sum(1 for t in db.values() if t.get("status") == "closed")
        deleted_t = sum(1 for t in db.values() if t.get("status") == "deleted")

        by_cat = {}
        for t in db.values():
            cat = t.get("category", "unknown")
            by_cat[cat] = by_cat.get(cat, 0) + 1

        embed = discord.Embed(
            title="\U0001F4CA Ticket Statistics",
            color=hex_to_color(bot.cfg["embed_color"]),
            timestamp=datetime.utcnow()
        )
        embed.add_field(name="Total", value=str(total), inline=True)
        embed.add_field(name="Open", value=str(open_t), inline=True)
        embed.add_field(name="Closed", value=str(closed_t), inline=True)
        embed.add_field(name="Deleted", value=str(deleted_t), inline=True)
        embed.add_field(name="​", value="​", inline=True)
        embed.add_field(name="​", value="​", inline=True)

        if by_cat:
            cat_lines = "\n".join(f"**{k}**: {v}" for k, v in by_cat.items())
            embed.add_field(name="By Category", value=cat_lines, inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @bot.tree.command(name="close", description="Close the current ticket.", guild=guild_obj)
    async def cmd_close(interaction: discord.Interaction):
        db = load_tickets_db()
        tid = str(interaction.channel.id)
        entry = db.get(tid)
        if not entry:
            await interaction.response.send_message("❌ This is not a ticket channel.", ephemeral=True)
            return
        if entry["status"] == "closed":
            await interaction.response.send_message(bot.cfg["messages"]["already_closed"], ephemeral=True)
            return

        allowed_ids = set(bot.cfg.get("support_role_ids", []) + bot.cfg.get("admin_role_ids", []))
        is_staff = any(r.id in allowed_ids for r in interaction.user.roles) or interaction.user.guild_permissions.administrator
        is_opener = interaction.user.id == entry["opener_id"]

        if not is_staff and not is_opener:
            await interaction.response.send_message(bot.cfg["messages"]["no_permission"], ephemeral=True)
            return

        await interaction.response.send_modal(CloseConfirmModal(config=bot.cfg, log=bot.log, bot_ref=bot, entry=entry, tid=tid))

    @bot.tree.command(name="add", description="Add a user to the current ticket.", guild=guild_obj)
    async def cmd_add(interaction: discord.Interaction, user: discord.Member):
        db = load_tickets_db()
        tid = str(interaction.channel.id)
        if not db.get(tid):
            await interaction.response.send_message("❌ Not a ticket channel.", ephemeral=True)
            return

        allowed_ids = set(bot.cfg.get("support_role_ids", []) + bot.cfg.get("admin_role_ids", []))
        is_staff = any(r.id in allowed_ids for r in interaction.user.roles) or interaction.user.guild_permissions.administrator
        if not is_staff:
            await interaction.response.send_message(bot.cfg["messages"]["no_permission"], ephemeral=True)
            return

        await interaction.channel.set_permissions(user, read_messages=True, send_messages=True)
        msg = bot.cfg["messages"]["ticket_added_user"].format(added_user=user.mention, user=interaction.user.mention)
        embed = discord.Embed(description=msg, color=hex_to_color(bot.cfg["embed_color"]))
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="remove", description="Remove a user from the current ticket.", guild=guild_obj)
    async def cmd_remove(interaction: discord.Interaction, user: discord.Member):
        db = load_tickets_db()
        tid = str(interaction.channel.id)
        if not db.get(tid):
            await interaction.response.send_message("❌ Not a ticket channel.", ephemeral=True)
            return

        allowed_ids = set(bot.cfg.get("support_role_ids", []) + bot.cfg.get("admin_role_ids", []))
        is_staff = any(r.id in allowed_ids for r in interaction.user.roles) or interaction.user.guild_permissions.administrator
        if not is_staff:
            await interaction.response.send_message(bot.cfg["messages"]["no_permission"], ephemeral=True)
            return

        await interaction.channel.set_permissions(user, overwrite=None)
        msg = bot.cfg["messages"]["ticket_removed_user"].format(removed_user=user.mention, user=interaction.user.mention)
        embed = discord.Embed(description=msg, color=hex_to_color(bot.cfg["embed_color"]))
        await interaction.response.send_message(embed=embed)

    @bot.tree.command(name="reload", description="Reload the config without restarting.", guild=guild_obj)
    @is_admin()
    async def cmd_reload(interaction: discord.Interaction):
        try:
            new_cfg = load_config()
            bot.cfg.update(new_cfg)
            await interaction.response.send_message("✅ Config reloaded.", ephemeral=True)
            bot.log.info(f"Config reloaded by {interaction.user}")
        except Exception as e:
            await interaction.response.send_message(f"❌ Reload failed: {e}", ephemeral=True)
            bot.log.error(f"Config reload error: {e}")

    @cmd_panel.error
    @cmd_stats.error
    @cmd_reload.error
    async def admin_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(bot.cfg["messages"]["no_permission"], ephemeral=True)
        else:
            bot.log.error(f"Command error: {error}", exc_info=True)


# -----------------------------------------------
# ENTRY POINT
# -----------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Ticket Bot - Components v2")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    parser.add_argument("--log-dir", default="logs", help="Directory for log files (default: logs)")
    parser.add_argument("--config", default="config.json", help="Path to config file (default: config.json)")
    args = parser.parse_args()

    global CONFIG_PATH, TICKETS_DB_PATH
    CONFIG_PATH = Path(args.config)
    TICKETS_DB_PATH = Path(args.config).parent / "tickets.json"

    log = setup_logging(log_dir=args.log_dir, debug=args.debug)
    log.info("=== Ticket Bot Starting ===")

    config = load_config()

    # Allow the environment (e.g. Railway) to supply secrets without
    # committing them to a file. Env vars override config.json.
    env_token = os.environ.get("DISCORD_TOKEN")
    if env_token:
        config["token"] = env_token
    env_guild = os.environ.get("DISCORD_GUILD_ID")
    if env_guild and env_guild.isdigit():
        config["guild_id"] = int(env_guild)

    if not config.get("token") or config["token"] == "YOUR_BOT_TOKEN_HERE":
        log.error("No bot token found. Set the DISCORD_TOKEN env var or 'token' in config.json.")
        sys.exit(1)

    if not config.get("guild_id"):
        log.error("No guild_id set. Set the DISCORD_GUILD_ID env var or 'guild_id' in config.json.")
        sys.exit(1)

    bot = TicketBot(config=config, log=log)
    register_commands(bot)

    log.info(f"Starting bot for guild {config['guild_id']}")
    bot.run(config["token"], log_handler=None)


if __name__ == "__main__":
    main()
