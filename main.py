import os
import json
import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime, timezone

# ==================================================
# BOT CONFIGURATION
# ==================================================

TOKEN = os.getenv("DISCORD_TOKEN")
CONFIG_FILE = "rrp_config.json"

RRP_GUILD_ID = 1563964877343821895
MY_GUILD_ID = 1509231761329098862

SERVER_NAME = "🚨[RRP] Realistic RP"
SERVER_OWNER_NAME = "DragonSlayer"
SERVER_CODE = "ctq60qw6"
SERVER_QUICK_JOIN = "https://www.roblox.com/share?v=v2&code=5ihdm3h6np36hg"

GUILD_IDS = (RRP_GUILD_ID, MY_GUILD_ID)

# ==================================================
# CONFIGURATION SETTINGS
# NO DEFAULT CHANNEL OR ROLE IDS
# ==================================================

CHANNEL_SETTINGS = {
    "BLACKLIST_PUBLIC_CHANNEL": "Blacklist Public Channel",
    "BLACKLIST_LOG_CHANNEL": "Blacklist Log Channel",
    "TRAINING_PUBLIC_CHANNEL": "Training Public Channel",
    "TRAINING_LOG_CHANNEL": "Training Log Channel",
    "ANNOUNCEMENT_CHANNEL": "Training Announcement Channel",
    "RESULTS_CHANNEL": "Training Results Channel",
    "LOG_CHANNEL": "General Log Channel",
    "RETIREMENT_PUBLIC_CHANNEL": "Retirement Public Channel",
    "RETIREMENT_REQUEST_CHANNEL": "Retirement Request Channel",
    "RETIREMENT_LOG_CHANNEL": "Retirement Log Channel",
    "SERVER_ANNOUNCEMENT_CHANNEL": "Server Announcement Channel",
}

ROLE_SETTINGS = {
    "BLACKLIST_PERMISSION": "Blacklist Permission",
    "TRAINING_PERMISSION": "Training Permission",
    "TRAINING_TEAM": "Training Team",
    "COMMAND_REMOVAL_PERMISSION": "Command Removal Permission",
    "RETIREMENT_PERMISSION": "Retirement Permission",
    "SERVER_ANNOUNCEMENT_PERMISSION": "Server Announcement Permission",
    "FOUNDERSHIP_ROLE": "Foundership Role",
    "STAFF_ON_TRAINING": "Staff On Training Role",
    "STAFF_TEAM": "Staff Team Role",
    "JUNIOR_MODERATOR": "Junior Moderator Role",
    "COMMUNITY_MEMBER": "Community Member Role",
    "TRAINING_WARNING_ROLE": "Training Warning Role",
    "RETIREMENT_PING_ROLE": "Retirement Ping Role",
    "SERVER_PING_ROLE": "Server Ping Role",
}

CONFIG_SETTINGS = {**CHANNEL_SETTINGS, **ROLE_SETTINGS}
EMPTY_CONFIG = {name: None for name in CONFIG_SETTINGS}

# ==================================================
# MULTI-SERVER CONFIGURATION STORAGE
# ==================================================

config_data = {"guilds": {}}


def save_config():
    temporary_file = CONFIG_FILE + ".tmp"

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(config_data, file, indent=4)

    os.replace(temporary_file, CONFIG_FILE)


def load_config():
    global config_data

    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as file:
                loaded = json.load(file)

            # Only accept the new multi-server format.
            # Old flat configurations are deliberately discarded.
            if isinstance(loaded, dict) and isinstance(loaded.get("guilds"), dict):
                config_data = {"guilds": loaded["guilds"]}
            else:
                config_data = {"guilds": {}}

        else:
            config_data = {"guilds": {}}

        # Both servers start with empty settings.
        for guild_id in GUILD_IDS:
            key = str(guild_id)

            if key not in config_data["guilds"]:
                config_data["guilds"][key] = EMPTY_CONFIG.copy()

        # Normalize every server's settings.
        for guild_id, settings in list(config_data["guilds"].items()):
            normalized = EMPTY_CONFIG.copy()

            if isinstance(settings, dict):
                for name in CONFIG_SETTINGS:
                    value = settings.get(name)

                    try:
                        value = int(value) if value is not None else None
                    except (TypeError, ValueError):
                        value = None

                    normalized[name] = value if value and value > 0 else None

            config_data["guilds"][guild_id] = normalized

        save_config()

    except (OSError, json.JSONDecodeError, TypeError, ValueError) as error:
        print(f"Configuration loading error: {error}")
        config_data = {"guilds": {}}

        for guild_id in GUILD_IDS:
            config_data["guilds"][str(guild_id)] = EMPTY_CONFIG.copy()

        save_config()


def get_config(guild):
    if guild is None:
        return EMPTY_CONFIG.copy()

    key = str(guild.id)

    if key not in config_data["guilds"]:
        config_data["guilds"][key] = EMPTY_CONFIG.copy()
        save_config()

    return config_data["guilds"][key]


def get_setting(guild, name):
    return get_config(guild).get(name)


def set_setting(guild, name, value):
    if guild is None or name not in CONFIG_SETTINGS:
        raise ValueError("Invalid server or setting.")

    get_config(guild)[name] = int(value)
    save_config()


def reset_config(guild):
    if guild is None:
        raise ValueError("Server not found.")

    config_data["guilds"][str(guild.id)] = EMPTY_CONFIG.copy()
    save_config()


load_config()

# ==================================================
# COLOURS
# ==================================================

RED = discord.Colour.red()
ORANGE = discord.Colour.orange()
GREEN = discord.Colour.green()
BLUE = discord.Colour.blue()
PURPLE = discord.Colour.purple()

# ==================================================
# BOT SETUP
# ==================================================

intents = discord.Intents.default()
intents.guilds = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

views_registered = False
confirmed_retirement_messages = set()

# ==================================================
# GENERAL HELPERS
# ==================================================

def make_embed(title, colour, description=None):
    embed = discord.Embed(
        title=title,
        description=description,
        colour=colour,
        timestamp=datetime.now(timezone.utc)
    )
    embed.set_footer(text="RRP | Staff Management")
    return embed


def add_field(embed, name, value):
    value = str(value) if value else "Not provided"

    if len(value) > 1024:
        value = value[:1021] + "..."

    embed.add_field(name=name, value=value, inline=False)


def add_proofs(embed, attachments):
    links = []

    for attachment in attachments:
        if attachment:
            filename = discord.utils.escape_markdown(attachment.filename)
            links.append(f"[{filename}]({attachment.url})")

    if links:
        embed.add_field(
            name="Proof / Evidence",
            value="\n".join(links)[:1024],
            inline=False
        )


def has_access(interaction, setting_name):
    if not isinstance(interaction.user, discord.Member):
        return False

    if interaction.user.guild_permissions.administrator:
        return True

    role_id = get_setting(interaction.guild, setting_name)

    if not role_id:
        return False

    return any(role.id == role_id for role in interaction.user.roles)


def get_role(guild, setting_name):
    role_id = get_setting(guild, setting_name)

    if not role_id:
        raise ValueError(
            f"{ROLE_SETTINGS[setting_name]} is not configured. Use /config."
        )

    role = guild.get_role(role_id)

    if role is None:
        raise ValueError(
            f"{ROLE_SETTINGS[setting_name]} is unavailable. "
            "Please configure it again using /config."
        )

    return role


def get_channel(guild, setting_name):
    channel_id = get_setting(guild, setting_name)

    if not channel_id:
        return None

    channel = guild.get_channel(channel_id)

    if not isinstance(channel, discord.TextChannel):
        return None

    if channel.guild.id != guild.id:
        return None

    return channel


async def send_channel_message(guild, setting_name, embed):
    channel = get_channel(guild, setting_name)

    if channel is None:
        print(f"Channel unavailable: {setting_name}")
        return False

    try:
        await channel.send(embed=embed)
        return True
    except discord.HTTPException as error:
        print(f"Channel message failed: {error}")
        return False


async def send_dm(user_id, embed):
    try:
        user = await bot.fetch_user(int(user_id))
        await user.send(embed=embed)
        return True
    except (ValueError, discord.HTTPException) as error:
        print(f"DM failed: {error}")
        return False


async def send_notifications(
    guild,
    public_setting,
    log_setting,
    public_embed,
    log_embed,
    user_id,
    dm_embed
):
    public_sent = await send_channel_message(
        guild, public_setting, public_embed
    )
    log_sent = await send_channel_message(
        guild, log_setting, log_embed
    )
    dm_sent = await send_dm(user_id, dm_embed)

    return public_sent, log_sent, dm_sent


def notification_result(public_sent, log_sent, dm_sent):
    return (
        "**Operation completed.**\n"
        f"Public announcement: {'Sent' if public_sent else 'Failed'}\n"
        f"Staff log: {'Sent' if log_sent else 'Failed'}\n"
        f"DM: {'Sent' if dm_sent else 'Failed'}"
    )


async def log_action(guild, message):
    channel = get_channel(guild, "LOG_CHANNEL")

    if channel:
        try:
            await channel.send(message)
        except discord.HTTPException as error:
            print(f"Log failed: {error}")


def require_settings(interaction, *names):
    for name in names:
        value = get_setting(interaction.guild, name)

        if not value:
            return (
                f"**{CONFIG_SETTINGS[name]}** is not configured. "
                "Please use `/config` first."
            )

        if name in CHANNEL_SETTINGS:
            channel = interaction.guild.get_channel(value)

            if not isinstance(channel, discord.TextChannel):
                return (
                    f"**{CHANNEL_SETTINGS[name]}** is invalid. "
                    "Please select it again in `/config`."
                )
        else:
            role = interaction.guild.get_role(value)

            if role is None:
                return (
                    f"**{ROLE_SETTINGS[name]}** is invalid. "
                    "Please select it again in `/config`."
                )

    return None


def allowed_training():
    async def predicate(interaction):
        if interaction.guild is None:
            return False

        return has_access(interaction, "TRAINING_TEAM")

    return app_commands.check(predicate)


def is_config_admin(interaction):
    return (
        isinstance(interaction.user, discord.Member)
        and interaction.user.guild_permissions.administrator
    )


# ==================================================
# CONFIGURATION PANEL
# ==================================================

def make_config_embed(guild):
    embed = make_embed(
        "SERVER CONFIGURATION",
        BLUE,
        f"Configuration for **{guild.name}**."
    )

    settings = get_config(guild)

    for name, label in CHANNEL_SETTINGS.items():
        channel_id = settings.get(name)
        channel = guild.get_channel(channel_id) if channel_id else None

        embed.add_field(
            name=f"Channel: {label}",
            value=channel.mention if channel else "Not configured",
            inline=False
        )

    for name, label in ROLE_SETTINGS.items():
        role_id = settings.get(name)
        role = guild.get_role(role_id) if role_id else None

        embed.add_field(
            name=f"Role: {label}",
            value=role.mention if role else "Not configured",
            inline=False
        )

    return embed


class ConfigChannelPicker(discord.ui.ChannelSelect):

    def __init__(self, setting_name):
        self.setting_name = setting_name

        super().__init__(
            placeholder="Select a text channel...",
            channel_types=[discord.ChannelType.text],
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can edit configuration.",
                ephemeral=True
            )

        channel = self.values[0]

        if channel.guild.id != interaction.guild.id:
            return await interaction.response.send_message(
                "You can only select a channel from this server.",
                ephemeral=True
            )

        try:
            set_setting(interaction.guild, self.setting_name, channel.id)
        except (OSError, ValueError) as error:
            return await interaction.response.send_message(
                f"Could not save setting: {error}",
                ephemeral=True
            )

        await interaction.response.edit_message(
            content=(
                f"**{CHANNEL_SETTINGS[self.setting_name]}** updated to "
                f"{channel.mention}."
            ),
            view=None
        )


class ConfigRolePicker(discord.ui.RoleSelect):

    def __init__(self, setting_name):
        self.setting_name = setting_name

        super().__init__(
            placeholder="Select a server role...",
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can edit configuration.",
                ephemeral=True
            )

        role = self.values[0]

        if role.guild.id != interaction.guild.id:
            return await interaction.response.send_message(
                "You can only select a role from this server.",
                ephemeral=True
            )

        try:
            set_setting(interaction.guild, self.setting_name, role.id)
        except (OSError, ValueError) as error:
            return await interaction.response.send_message(
                f"Could not save setting: {error}",
                ephemeral=True
            )

        await interaction.response.edit_message(
            content=(
                f"**{ROLE_SETTINGS[self.setting_name]}** updated to "
                f"{role.mention}."
            ),
            view=None
        )


class ConfigPickerView(discord.ui.View):

    def __init__(self, setting_name):
        super().__init__(timeout=180)

        if setting_name in CHANNEL_SETTINGS:
            self.add_item(ConfigChannelPicker(setting_name))
        else:
            self.add_item(ConfigRolePicker(setting_name))


class ConfigSettingSelect(discord.ui.Select):

    def __init__(self):
        options = [
            discord.SelectOption(
                label=label,
                value=name,
                description=f"Edit {label}"
            )
            for name, label in CONFIG_SETTINGS.items()
        ]

        super().__init__(
            placeholder="Choose a setting to edit...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can use this panel.",
                ephemeral=True
            )

        setting_name = self.values[0]

        await interaction.response.send_message(
            f"Select a value for **{CONFIG_SETTINGS[setting_name]}**:",
            view=ConfigPickerView(setting_name),
            ephemeral=True
        )


class ConfigResetConfirm(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(
        label="Confirm Reset",
        style=discord.ButtonStyle.danger
    )
    async def confirm_reset(self, interaction, button):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can reset configuration.",
                ephemeral=True
            )

        try:
            reset_config(interaction.guild)
        except (OSError, ValueError) as error:
            return await interaction.response.send_message(
                f"Reset failed: {error}",
                ephemeral=True
            )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(
            content="This server's configuration has been cleared.",
            view=self
        )

    @discord.ui.button(
        label="Cancel",
        style=discord.ButtonStyle.secondary
    )
    async def cancel_reset(self, interaction, button):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can use this panel.",
                ephemeral=True
            )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(
            content="Configuration reset cancelled.",
            view=self
        )


class ConfigurationPanel(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(ConfigSettingSelect())

    @discord.ui.button(
        label="View Configuration",
        style=discord.ButtonStyle.primary,
        row=1
    )
    async def view_config(self, interaction, button):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can view configuration.",
                ephemeral=True
            )

        await interaction.response.send_message(
            embed=make_config_embed(interaction.guild),
            ephemeral=True
        )

    @discord.ui.button(
        label="Reset Configuration",
        style=discord.ButtonStyle.danger,
        row=1
    )
    async def reset_config_button(self, interaction, button):
        if not is_config_admin(interaction):
            return await interaction.response.send_message(
                "Only server administrators can reset configuration.",
                ephemeral=True
            )

        await interaction.response.send_message(
            "Are you sure you want to clear this server's configuration?",
            view=ConfigResetConfirm(),
            ephemeral=True
        )


@bot.tree.command(
    name="config",
    description="Open this server's configuration panel."
)
@app_commands.guild_only()
async def config_command(interaction: discord.Interaction):
    if not is_config_admin(interaction):
        return await interaction.response.send_message(
            "Only server administrators can use this command.",
            ephemeral=True
        )

    get_config(interaction.guild)

    await interaction.response.send_message(
        embed=make_embed(
            "SERVER CONFIGURATION PANEL",
            BLUE,
            (
                "Select a setting from the dropdown.\n"
                "Then choose a channel or role from this server.\n\n"
                "**View Configuration:** See current settings.\n"
                "**Reset Configuration:** Clear this server's settings."
            )
        ),
        view=ConfigurationPanel(),
        ephemeral=True
    )


# ==================================================
# COMMAND REMOVAL CONFIRMATION
# ==================================================

class CommandRemovalView(discord.ui.View):

    def __init__(self, confirmed=False):
        super().__init__(timeout=None)

        if confirmed:
            for item in self.children:
                item.disabled = True
                item.label = "Removal Confirmed"

    @discord.ui.button(
        label="Confirm Removal",
        style=discord.ButtonStyle.success,
        custom_id="rrp:confirm_command_removal"
    )
    async def confirm_removal(self, interaction, button):
        if not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "You cannot use this button.",
                ephemeral=True
            )

        role_id = get_setting(interaction.guild, "FOUNDERSHIP_ROLE")

        if not role_id or not any(
            role.id == role_id for role in interaction.user.roles
        ):
            return await interaction.response.send_message(
                "Only Foundership can confirm this removal.",
                ephemeral=True
            )

        message = interaction.message

        if not message or not message.embeds:
            return await interaction.response.send_message(
                "Announcement could not be found.",
                ephemeral=True
            )

        embed = message.embeds[0]

        if embed.title == "COMMAND REMOVAL CONFIRMED":
            return await interaction.response.send_message(
                "This removal has already been confirmed.",
                ephemeral=True
            )

        embed.title = "COMMAND REMOVAL CONFIRMED"
        embed.colour = GREEN
        add_field(embed, "Confirmed By", interaction.user.mention)
        embed.timestamp = datetime.now(timezone.utc)

        await interaction.response.edit_message(
            embed=embed,
            view=CommandRemovalView(confirmed=True)
        )


# ==================================================
# RETIREMENT CONFIRMATION
# ==================================================

class RetirementConfirmView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Confirm Retirement",
        style=discord.ButtonStyle.success,
        custom_id="rrp:retirement_confirm"
    )
    async def confirm_retirement(self, interaction, button):
        if not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "This button can only be used in the server.",
                ephemeral=True
            )

        role_id = get_setting(interaction.guild, "RETIREMENT_PING_ROLE")

        if not role_id or not any(
            role.id == role_id for role in interaction.user.roles
        ):
            return await interaction.response.send_message(
                "You do not have permission to confirm this retirement.",
                ephemeral=True
            )

        message = interaction.message

        if not message or not message.embeds:
            return await interaction.response.send_message(
                "Retirement request could not be found.",
                ephemeral=True
            )

        if message.id in confirmed_retirement_messages:
            return await interaction.response.send_message(
                "This retirement has already been confirmed.",
                ephemeral=True
            )

        confirmed_retirement_messages.add(message.id)
        await interaction.response.defer()

        try:
            embed = message.embeds[0].copy()
            add_field(embed, "Confirmation Status", "Confirmed")
            add_field(embed, "Confirmed By", interaction.user.mention)
            embed.timestamp = datetime.now(timezone.utc)

            for item in self.children:
                item.disabled = True
                item.label = "Retirement Confirmed"

            await interaction.edit_original_response(
                content=message.content,
                embed=embed,
                view=self
            )

            log_embed = make_embed(
                "RETIREMENT CONFIRMED",
                GREEN,
                "A retirement command-removal request has been confirmed."
            )

            add_field(log_embed, "Confirmed By", interaction.user.mention)
            add_field(log_embed, "Confirmation Message", message.jump_url)

            await send_channel_message(
                interaction.guild,
                "RETIREMENT_LOG_CHANNEL",
                log_embed
            )

        except discord.HTTPException as error:
            confirmed_retirement_messages.discard(message.id)
            print(f"Retirement confirmation failed: {error}")

            await interaction.followup.send(
                "Confirmation could not be completed. Please try again.",
                ephemeral=True
            )


# ==================================================
# SERVER ANNOUNCEMENT BUTTONS
# ==================================================

class ServerAnnouncementView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

        self.add_item(
            discord.ui.Button(
                label="Quick Join",
                style=discord.ButtonStyle.link,
                url=SERVER_QUICK_JOIN
            )
        )

    @discord.ui.button(
        label="Copy Server Code",
        style=discord.ButtonStyle.secondary,
        custom_id="rrp:copy_server_code"
    )
    async def copy_server_code(self, interaction, button):
        await interaction.response.send_message(
            f"Server Code:\n```{SERVER_CODE}```\n"
            "You can copy the code above.",
            ephemeral=True
        )


# ==================================================
# 1. BLACKLIST USER
# ==================================================

@bot.tree.command(name="blacklist-user", description="Blacklist a Discord user.")
@app_commands.guild_only()
@app_commands.describe(
    discord_username="Discord username",
    display_name="Discord display name",
    discord_id="Discord user ID",
    reason="Reason for blacklisting",
    roblox_display_name="Optional Roblox display name",
    roblox_username="Optional Roblox username",
    roblox_id="Optional Roblox ID",
    proof1="Optional proof 1",
    proof2="Optional proof 2",
    proof3="Optional proof 3",
    proof4="Optional proof 4",
    proof5="Optional proof 5"
)
async def blacklist_user(
    interaction: discord.Interaction,
    discord_username: str,
    display_name: str,
    discord_id: str,
    reason: str,
    roblox_display_name: str = None,
    roblox_username: str = None,
    roblox_id: str = None,
    proof1: discord.Attachment = None,
    proof2: discord.Attachment = None,
    proof3: discord.Attachment = None,
    proof4: discord.Attachment = None,
    proof5: discord.Attachment = None
):
    if not has_access(interaction, "BLACKLIST_PERMISSION"):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    error = require_settings(
        interaction,
        "BLACKLIST_PUBLIC_CHANNEL",
        "BLACKLIST_LOG_CHANNEL"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    public = make_embed("USER BLACKLIST", RED, "A user has been blacklisted from RRP.")
    log = make_embed("USER BLACKLIST | STAFF RECORD", RED)

    for embed in (public, log):
        for name, value in [
            ("Discord Username", discord_username),
            ("Display Name", display_name),
            ("Discord ID", discord_id),
            ("Roblox Display Name", roblox_display_name),
            ("Roblox Username", roblox_username),
            ("Roblox ID", roblox_id),
            ("Reason", reason)
        ]:
            add_field(embed, name, value)

    add_field(log, "Blacklisted By", interaction.user.mention)

    proofs = [proof1, proof2, proof3, proof4, proof5]
    add_proofs(public, proofs)
    add_proofs(log, proofs)

    dm = make_embed("BLACKLIST NOTICE", RED, "You have been blacklisted from RRP.")
    add_field(dm, "Reason", reason)

    await interaction.response.defer(ephemeral=True)

    results = await send_notifications(
        interaction.guild,
        "BLACKLIST_PUBLIC_CHANNEL",
        "BLACKLIST_LOG_CHANNEL",
        public,
        log,
        discord_id,
        dm
    )

    await interaction.followup.send(notification_result(*results), ephemeral=True)


# ==================================================
# 2. BLACKLIST SERVER
# ==================================================

@bot.tree.command(name="blacklist-server", description="Blacklist a Discord server.")
@app_commands.guild_only()
@app_commands.describe(
    discord_server_name="Discord server name",
    discord_server_id="Discord server ID",
    discord_owner_username="Discord owner username",
    discord_owner_id="Discord owner ID",
    roblox_server_name="Roblox server name",
    roblox_owner_display_name="Roblox owner display name",
    roblox_owner_username="Roblox owner username",
    roblox_owner_id="Roblox owner ID",
    reason="Reason for blacklisting",
    proof1="Optional proof 1",
    proof2="Optional proof 2",
    proof3="Optional proof 3",
    proof4="Optional proof 4",
    proof5="Optional proof 5"
)
async def blacklist_server(
    interaction: discord.Interaction,
    discord_server_name: str,
    discord_server_id: str,
    discord_owner_username: str,
    discord_owner_id: str,
    roblox_server_name: str,
    roblox_owner_display_name: str,
    roblox_owner_username: str,
    roblox_owner_id: str,
    reason: str,
    proof1: discord.Attachment = None,
    proof2: discord.Attachment = None,
    proof3: discord.Attachment = None,
    proof4: discord.Attachment = None,
    proof5: discord.Attachment = None
):
    if not has_access(interaction, "BLACKLIST_PERMISSION"):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    error = require_settings(
        interaction,
        "BLACKLIST_PUBLIC_CHANNEL",
        "BLACKLIST_LOG_CHANNEL"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    public = make_embed("SERVER BLACKLIST", RED, "A Discord server has been blacklisted from RRP.")
    log = make_embed("SERVER BLACKLIST | STAFF RECORD", RED)

    fields = [
        ("Discord Server Name", discord_server_name),
        ("Discord Server ID", discord_server_id),
        ("Discord Owner Username", discord_owner_username),
        ("Discord Owner ID", discord_owner_id),
        ("Roblox Server Name", roblox_server_name),
        ("Roblox Owner Display Name", roblox_owner_display_name),
        ("Roblox Owner Username", roblox_owner_username),
        ("Roblox Owner ID", roblox_owner_id),
        ("Reason", reason)
    ]

    for embed in (public, log):
        for name, value in fields:
            add_field(embed, name, value)

    add_field(log, "Blacklisted By", interaction.user.mention)

    proofs = [proof1, proof2, proof3, proof4, proof5]
    add_proofs(public, proofs)
    add_proofs(log, proofs)

    dm = make_embed(
        "SERVER BLACKLIST NOTICE",
        RED,
        "Your Discord server has been blacklisted from RRP."
    )
    add_field(dm, "Server", discord_server_name)
    add_field(dm, "Reason", reason)

    await interaction.response.defer(ephemeral=True)

    results = await send_notifications(
        interaction.guild,
        "BLACKLIST_PUBLIC_CHANNEL",
        "BLACKLIST_LOG_CHANNEL",
        public,
        log,
        discord_owner_id,
        dm
    )

    await interaction.followup.send(notification_result(*results), ephemeral=True)


# ==================================================
# 3. TRAINING WARNING
# ==================================================

@bot.tree.command(name="training-warning", description="Issue a training warning.")
@app_commands.guild_only()
@app_commands.describe(member="Staff member receiving the warning", reason="Reason")
async def training_warning(interaction: discord.Interaction, member: discord.Member, reason: str):
    if not has_access(interaction, "TRAINING_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(
        interaction,
        "TRAINING_WARNING_ROLE",
        "TRAINING_PUBLIC_CHANNEL",
        "TRAINING_LOG_CHANNEL"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    role = get_role(interaction.guild, "TRAINING_WARNING_ROLE")
    await interaction.response.defer(ephemeral=True)

    try:
        await member.add_roles(role, reason=f"Training warning by {interaction.user}")
    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not give warning role: {error}", ephemeral=True)

    public = make_embed("TRAINING WARNING", ORANGE, f"{member.mention} has received a training warning.")
    log = make_embed("TRAINING WARNING | STAFF RECORD", ORANGE)

    for embed in (public, log):
        add_field(embed, "Staff Member", member.mention)
        add_field(embed, "Staff ID", member.id)
        add_field(embed, "Reason", reason)

    add_field(log, "Issued By", interaction.user.mention)

    dm = make_embed("TRAINING WARNING", ORANGE, "You have received a training warning.")
    add_field(dm, "Reason", reason)

    results = await send_notifications(
        interaction.guild,
        "TRAINING_PUBLIC_CHANNEL",
        "TRAINING_LOG_CHANNEL",
        public,
        log,
        member.id,
        dm
    )

    await interaction.followup.send(notification_result(*results), ephemeral=True)


# ==================================================
# 4. TRAINING REMOVAL
# ==================================================

@bot.tree.command(name="training-removal", description="Remove a staff member from training.")
@app_commands.guild_only()
@app_commands.describe(member="Staff member being removed", reason="Reason for removal")
async def training_removal(interaction: discord.Interaction, member: discord.Member, reason: str):
    if not has_access(interaction, "TRAINING_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(
        interaction,
        "STAFF_ON_TRAINING",
        "COMMUNITY_MEMBER",
        "TRAINING_PUBLIC_CHANNEL",
        "TRAINING_LOG_CHANNEL"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    training_role = get_role(interaction.guild, "STAFF_ON_TRAINING")
    community_role = get_role(interaction.guild, "COMMUNITY_MEMBER")

    await interaction.response.defer(ephemeral=True)

    try:
        if training_role in member.roles:
            await member.remove_roles(training_role, reason=f"Training removal by {interaction.user}")

        if community_role not in member.roles:
            await member.add_roles(community_role, reason=f"Training removal by {interaction.user}")

    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not update roles: {error}", ephemeral=True)

    public = make_embed("TRAINING REMOVAL", ORANGE, f"{member.mention} has been removed from staff training.")
    log = make_embed("TRAINING REMOVAL | STAFF RECORD", ORANGE)

    for embed in (public, log):
        add_field(embed, "Staff Member", member.mention)
        add_field(embed, "Staff ID", member.id)
        add_field(embed, "Reason", reason)

    add_field(log, "Removed By", interaction.user.mention)

    dm = make_embed("TRAINING REMOVAL", ORANGE, "You have been removed from staff training.")
    add_field(dm, "Reason", reason)

    results = await send_notifications(
        interaction.guild,
        "TRAINING_PUBLIC_CHANNEL",
        "TRAINING_LOG_CHANNEL",
        public,
        log,
        member.id,
        dm
    )

    await interaction.followup.send(notification_result(*results), ephemeral=True)


# ==================================================
# 5. TRAINING ANNOUNCEMENT
# ==================================================

@bot.tree.command(name="training-announcement", description="Announce a new training session.")
@app_commands.guild_only()
@app_commands.describe(host="Training host", co_host="Training co-host", age_group="Age group")
@allowed_training()
async def training_announcement(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    age_group: str
):
    error = require_settings(interaction, "ANNOUNCEMENT_CHANNEL", "STAFF_ON_TRAINING")

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    channel = get_channel(interaction.guild, "ANNOUNCEMENT_CHANNEL")
    training_role = get_role(interaction.guild, "STAFF_ON_TRAINING")

    embed = discord.Embed(
        title="Training Announcement",
        description="A new training session is available!",
        color=BLUE
    )
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Age Group", value=age_group)
    embed.set_footer(text="RRP Training Department")

    try:
        message = await channel.send(
            content=training_role.mention,
            embed=embed,
            allowed_mentions=discord.AllowedMentions(roles=True)
        )

        thread = await message.create_thread(name=f"Training - {host.display_name}")

    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not post training: {error}", ephemeral=True)

    await log_action(
        interaction.guild,
        f"Training announced by {interaction.user.mention}. Host: {host.mention} | Co-host: {co_host.mention}"
    )

    await interaction.followup.send(
        f"Announcement posted: {message.jump_url}\nThread created: {thread.mention}",
        ephemeral=True
    )


# ==================================================
# 6. TRAINING CANCELLED
# ==================================================

@bot.tree.command(name="training-cancelled", description="Cancel a training session.")
@app_commands.guild_only()
@app_commands.describe(host="Training host", co_host="Training co-host", reason="Reason", note="Additional note")
@allowed_training()
async def training_cancelled(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    reason: str,
    note: str
):
    if not isinstance(interaction.channel, discord.Thread):
        return await interaction.response.send_message("Use this command inside the training thread.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(title="Training Cancelled", color=RED)
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Reason", value=reason, inline=False)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)
    await interaction.channel.edit(locked=True, archived=True)

    await log_action(interaction.guild, f"Training cancelled by {interaction.user.mention}.")
    await interaction.followup.send("Training cancelled and thread locked.", ephemeral=True)


# ==================================================
# 7. TRAINING COMPLETE
# ==================================================

@bot.tree.command(name="training-complete", description="Mark a training session as complete.")
@app_commands.guild_only()
@app_commands.describe(host="Training host", co_host="Training co-host", trainee="Trainee", note="Additional note")
@allowed_training()
async def training_complete(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    note: str
):
    if not isinstance(interaction.channel, discord.Thread):
        return await interaction.response.send_message("Use this command inside the training thread.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(title="Training Completed", color=GREEN)
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Trainee", value=trainee.mention)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)
    await interaction.channel.edit(locked=True, archived=True)

    await log_action(interaction.guild, f"Training completed by {interaction.user.mention}.")
    await interaction.followup.send("Training completed and thread locked.", ephemeral=True)


# ==================================================
# TRAINING RESULT HELPER
# ==================================================

async def training_result(interaction, host, co_host, trainee, result, note, passed):
    error = require_settings(
        interaction,
        "STAFF_ON_TRAINING",
        "STAFF_TEAM",
        "JUNIOR_MODERATOR",
        "COMMUNITY_MEMBER",
        "RESULTS_CHANNEL"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild

    try:
        training_role = get_role(guild, "STAFF_ON_TRAINING")
        staff_team = get_role(guild, "STAFF_TEAM")
        junior_mod = get_role(guild, "JUNIOR_MODERATOR")
        community = get_role(guild, "COMMUNITY_MEMBER")

        if passed:
            await trainee.remove_roles(training_role, reason="Training passed")
            await trainee.add_roles(staff_team, junior_mod, reason="Training passed")

            title = "Training Passed"
            colour = GREEN
            role_message = "Staff Team and Junior Moderator roles granted."

            dm_message = (
                "Congratulations!\n"
                "You have successfully passed your training!\n"
                "You have been promoted to Junior Moderator.\n"
                "Make sure to read all staff rules and regulations.\n"
                "We wish you the best of luck in your new role!"
            )

        else:
            await trainee.remove_roles(training_role, reason="Training failed")
            await trainee.add_roles(community, reason="Training failed")

            title = "Training Failed"
            colour = RED
            role_message = "Community Member role granted."

            dm_message = (
                "Training Results\n"
                "Unfortunately, you did not pass your training.\n"
                "Your Staff on Training role has been removed.\n"
                "You have been assigned the Community Member role.\n"
                "Thank you for your time and effort!"
            )

    except (discord.HTTPException, ValueError) as error:
        return await interaction.followup.send(f"Could not update trainee roles: {error}", ephemeral=True)

    try:
        await trainee.send(dm_message)
    except discord.HTTPException as error:
        print(f"Could not DM trainee: {error}")

    embed = discord.Embed(title=title, color=colour)
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Trainee", value=trainee.mention)
    embed.add_field(name="Result", value=result, inline=False)
    embed.add_field(name="Note", value=note, inline=False)
    embed.set_footer(text=role_message)

    channel = get_channel(guild, "RESULTS_CHANNEL")

    try:
        await channel.send(embed=embed)
    except discord.HTTPException as error:
        return await interaction.followup.send(
            f"Roles updated, but results could not be posted: {error}",
            ephemeral=True
        )

    await log_action(
        guild,
        f"{title} | Trainee: {trainee.mention} | Processed by: {interaction.user.mention}"
    )

    await interaction.followup.send(f"{title}. {role_message}", ephemeral=True)


# ==================================================
# 8. TRAINING PASSED
# ==================================================

@bot.tree.command(name="training-passed", description="Record a trainee as passed.")
@app_commands.guild_only()
@app_commands.describe(host="Training host", co_host="Training co-host", trainee="Trainee", result="Training result", note="Additional note")
@allowed_training()
async def training_passed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):
    await training_result(interaction, host, co_host, trainee, result, note, True)


# ==================================================
# 9. TRAINING FAILED
# ==================================================

@bot.tree.command(name="training-failed", description="Record a trainee as failed.")
@app_commands.guild_only()
@app_commands.describe(host="Training host", co_host="Training co-host", trainee="Trainee", result="Training result", note="Additional note")
@allowed_training()
async def training_failed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):
    await training_result(interaction, host, co_host, trainee, result, note, False)


# ==================================================
# 10. COMMAND REMOVAL
# ==================================================

@bot.tree.command(name="command-removal", description="Announce the removal of an in-game command.")
@app_commands.guild_only()
@app_commands.describe(
    member="Discord member being removed",
    user_name="Discord username",
    user_id="Discord user ID",
    roblox_display_name="Roblox display name",
    roblox_username="Roblox username",
    roblox_id="Roblox ID",
    reason="Reason for command removal"
)
async def command_removal(
    interaction: discord.Interaction,
    member: discord.Member,
    user_name: str,
    user_id: str,
    roblox_display_name: str,
    roblox_username: str,
    roblox_id: str,
    reason: str
):
    if not has_access(interaction, "COMMAND_REMOVAL_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(interaction, "FOUNDERSHIP_ROLE")

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    foundership_id = get_setting(interaction.guild, "FOUNDERSHIP_ROLE")

    embed = make_embed("COMMAND REMOVAL", RED, "An in-game command removal has been requested.")

    for name, value in [
        ("Discord Member", member.mention),
        ("Discord Username", user_name),
        ("Discord ID", user_id),
        ("Roblox Display Name", roblox_display_name),
        ("Roblox Username", roblox_username),
        ("Roblox ID", roblox_id),
        ("Reason", reason),
        ("Requested By", interaction.user.mention)
    ]:
        add_field(embed, name, value)

    try:
        await interaction.channel.send(
            content=f"<@&{foundership_id}>",
            embed=embed,
            view=CommandRemovalView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )
    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not post announcement: {error}", ephemeral=True)

    await interaction.followup.send("Command removal announcement successfully posted.", ephemeral=True)


# ==================================================
# 11. RETIREMENT
# ==================================================

@bot.tree.command(name="retirement", description="Announce a staff member's retirement.")
@app_commands.guild_only()
@app_commands.describe(
    member="Staff member retiring",
    rank="Staff rank before retirement",
    roblox_display="Roblox display name",
    roblox_id="Roblox user ID",
    roblox_username="Roblox username",
    retired_day="Retirement date",
    reason="Reason for retirement",
    tributes="Tributes or farewell message"
)
async def retirement(
    interaction: discord.Interaction,
    member: discord.Member,
    rank: str,
    roblox_display: str,
    roblox_id: str,
    roblox_username: str,
    retired_day: str,
    reason: str,
    tributes: str = "Not provided"
):
    if not has_access(interaction, "RETIREMENT_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(
        interaction,
        "RETIREMENT_PUBLIC_CHANNEL",
        "RETIREMENT_LOG_CHANNEL",
        "RETIREMENT_REQUEST_CHANNEL",
        "RETIREMENT_PING_ROLE"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    details = [
        ("Discord Username", member.name),
        ("Discord Display Name", member.display_name),
        ("Discord ID", member.id),
        ("Staff Rank", rank),
        ("Roblox Display Name", roblox_display),
        ("Roblox Username", roblox_username),
        ("Roblox ID", roblox_id),
        ("Retirement Date", retired_day),
        ("Reason", reason),
        ("Tributes", tributes)
    ]

    public = make_embed(
        "STAFF RETIREMENT",
        PURPLE,
        f"{member.mention} has officially retired from RRP."
    )

    request = make_embed(
        "RETIREMENT | COMMAND REMOVAL REQUEST",
        PURPLE,
        (
            f"A staff member has officially retired from RRP.\n\n"
            f"Please process the required role and command removals for {member.mention}."
        )
    )

    log = make_embed("RETIREMENT | STAFF RECORD", PURPLE)

    for name, value in details:
        add_field(public, name, value)
        add_field(request, name, value)
        add_field(log, name, value)

    add_field(
        request,
        "Required Actions",
        (
            "1. Remove the member's staff roles.\n"
            "2. Remove their staff commands and permissions.\n"
            "3. Update the staff records.\n"
            "4. Confirm once the removal process is complete."
        )
    )

    add_field(request, "Processed By", interaction.user.mention)
    add_field(log, "Processed By", interaction.user.mention)

    dm = make_embed("RETIREMENT CONFIRMATION", PURPLE, "Your retirement from RRP has been announced.")

    for name, value in [
        ("Staff Rank", rank),
        ("Retirement Date", retired_day),
        ("Reason", reason),
        ("Tributes", tributes)
    ]:
        add_field(dm, name, value)

    public_sent = await send_channel_message(interaction.guild, "RETIREMENT_PUBLIC_CHANNEL", public)
    log_sent = await send_channel_message(interaction.guild, "RETIREMENT_LOG_CHANNEL", log)
    dm_sent = await send_dm(member.id, dm)

    request_sent = False
    request_channel = get_channel(interaction.guild, "RETIREMENT_REQUEST_CHANNEL")

    if request_channel:
        try:
            ping_role = get_role(interaction.guild, "RETIREMENT_PING_ROLE")

            await request_channel.send(
                content=ping_role.mention,
                embed=request,
                view=RetirementConfirmView(),
                allowed_mentions=discord.AllowedMentions(roles=True)
            )

            request_sent = True

        except (discord.HTTPException, ValueError) as error:
            print(f"Retirement request failed: {error}")

    await interaction.followup.send(
        "**Retirement announcement processed.**\n"
        f"Public announcement: {'Sent' if public_sent else 'Failed'}\n"
        f"Command removal request: {'Sent' if request_sent else 'Failed'}\n"
        f"Staff log: {'Sent' if log_sent else 'Failed'}\n"
        f"DM: {'Sent' if dm_sent else 'Failed'}",
        ephemeral=True
    )


# ==================================================
# 12. SERVER STARTUP
# ==================================================

@bot.tree.command(name="server-startup", description="Announce that the server is starting.")
@app_commands.guild_only()
async def server_startup(interaction: discord.Interaction):
    if not has_access(interaction, "SERVER_ANNOUNCEMENT_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(
        interaction,
        "SERVER_ANNOUNCEMENT_CHANNEL",
        "SERVER_PING_ROLE"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    channel = get_channel(interaction.guild, "SERVER_ANNOUNCEMENT_CHANNEL")
    ping_role = get_role(interaction.guild, "SERVER_PING_ROLE")

    embed = make_embed("🚨 SERVER STARTUP", GREEN, "The RRP server is starting! Join us in-game.")
    add_field(embed, "Server Name", SERVER_NAME)
    add_field(embed, "Server Owner", SERVER_OWNER_NAME)
    add_field(embed, "Server Code", f"`{SERVER_CODE}`")

    try:
        message = await channel.send(
            content=ping_role.mention,
            embed=embed,
            view=ServerAnnouncementView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )
    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not send startup announcement: {error}", ephemeral=True)

    await interaction.followup.send(
        f"Server startup announcement sent!\n{message.jump_url}",
        ephemeral=True
    )


# ==================================================
# 13. SERVER STATUS
# ==================================================

@bot.tree.command(name="server-status", description="Announce the current server status.")
@app_commands.guild_only()
@app_commands.describe(player_count="Current number of players in the server")
async def server_status(
    interaction: discord.Interaction,
    player_count: app_commands.Range[int, 0, 100000]
):
    if not has_access(interaction, "SERVER_ANNOUNCEMENT_PERMISSION"):
        return await interaction.response.send_message("You do not have permission.", ephemeral=True)

    error = require_settings(
        interaction,
        "SERVER_ANNOUNCEMENT_CHANNEL",
        "SERVER_PING_ROLE"
    )

    if error:
        return await interaction.response.send_message(error, ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    channel = get_channel(interaction.guild, "SERVER_ANNOUNCEMENT_CHANNEL")
    ping_role = get_role(interaction.guild, "SERVER_PING_ROLE")

    embed = make_embed("📊 SERVER STATUS", BLUE, "Here is the latest RRP server status.")
    add_field(embed, "Server Name", SERVER_NAME)
    add_field(embed, "Server Owner", SERVER_OWNER_NAME)
    add_field(embed, "Player Count", f"{player_count} players")
    add_field(embed, "Server Code", f"`{SERVER_CODE}`")

    try:
        message = await channel.send(
            content=ping_role.mention,
            embed=embed,
            view=ServerAnnouncementView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )
    except discord.HTTPException as error:
        return await interaction.followup.send(f"Could not send server status: {error}", ephemeral=True)

    await interaction.followup.send(
        f"Server status announcement sent!\n{message.jump_url}",
        ephemeral=True
    )


# ==================================================
# BOT STARTUP
# ==================================================

@bot.event
async def on_ready():
    global views_registered

    # Make sure both servers have independent, empty settings.
    for guild_id in GUILD_IDS:
        key = str(guild_id)

        if key not in config_data["guilds"]:
            config_data["guilds"][key] = EMPTY_CONFIG.copy()

    save_config()

    if not views_registered:
        bot.add_view(CommandRemovalView())
        bot.add_view(RetirementConfirmView())
        bot.add_view(ServerAnnouncementView())
        views_registered = True

    try:
        # Register commands directly in both servers.
        for guild_id in GUILD_IDS:
            guild_object = discord.Object(id=guild_id)

            bot.tree.copy_global_to(guild=guild_object)
            synced = await bot.tree.sync(guild=guild_object)

            print(f"Synced {len(synced)} commands to guild {guild_id}.")

    except Exception as error:
        print(f"Command sync failed: {error}")

    print(f"Logged in as {bot.user}")
    print("Multi-server configuration bot is ready!")


# ==================================================
# START BOT
# ==================================================

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing!")

bot.run(TOKEN)
