import os
import discord
from discord import app_commands
from discord.ext import commands
from datetime import datetime, timezone

# ==========================================
# BOT CONFIGURATION
# ==========================================

TOKEN = os.getenv("DISCORD_TOKEN")

# PERMISSION ROLES
BLACKLIST_PERMISSION = 1563964877394022415
TRAINING_PERMISSION = 1564262932945051699
TRAINING_TEAM = 1564262737331232788
COMMAND_REMOVAL_PERMISSION = 1563964877394022415
RETIREMENT_PERMISSION = 1563964877394022415

# SERVER ANNOUNCEMENT PERMISSION
SERVER_ANNOUNCEMENT_PERMISSION = 1563964877394022415

# COMMAND REMOVAL
FOUNDERSHIP_ROLE = 1569226112087883887

# TRAINING ROLES
STAFF_ON_TRAINING = 1563964877368852610
STAFF_TEAM = 1563964877368852608
JUNIOR_MODERATOR = 1563964877385760900
COMMUNITY_MEMBER = 1563964877368852603
TRAINING_WARNING_ROLE = 1584163181406851182

# BLACKLIST CHANNELS
BLACKLIST_PUBLIC_CHANNEL = 1563964878220165172
BLACKLIST_LOG_CHANNEL = 1584164467217006623

# TRAINING CHANNELS
TRAINING_PUBLIC_CHANNEL = 1563964879000567858
TRAINING_LOG_CHANNEL = 1564239531543236608
ANNOUNCEMENT_CHANNEL = 1563964878811570204
RESULTS_CHANNEL = 1574040892677824553
LOG_CHANNEL = 1582890767058206751

# RETIREMENT CHANNELS
RETIREMENT_PUBLIC_CHANNEL = 1582278018548899890
RETIREMENT_REQUEST_CHANNEL = 1563964879201767457
RETIREMENT_LOG_CHANNEL = 1585157073015013517
RETIREMENT_PING_ROLE = 1569226112087883887

# SERVER ANNOUNCEMENT SETTINGS
SERVER_ANNOUNCEMENT_CHANNEL = 1571205796916887864
SERVER_PING_ROLE = 1571408000004923523

SERVER_NAME = "🚨[RRP] Realistic RP"
SERVER_OWNER_NAME = "DragonSlayer"
SERVER_CODE = "ctq60qw6"

SERVER_QUICK_JOIN = (
    "https://www.roblox.com/share?v=v2&code=5ihdm3h6np36hg"
)

# COLOURS
RED = discord.Colour.red()
ORANGE = discord.Colour.orange()
GREEN = discord.Colour.green()
BLUE = discord.Colour.blue()
PURPLE = discord.Colour.purple()


# ==========================================
# BOT SETUP
# ==========================================

intents = discord.Intents.default()
intents.guilds = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

views_registered = False
confirmed_retirement_messages = set()


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def has_access(interaction, role_id):

    if not isinstance(interaction.user, discord.Member):
        return False

    if interaction.user.guild_permissions.administrator:
        return True

    return any(
        role.id == role_id
        for role in interaction.user.roles
    )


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

    embed.add_field(
        name=name,
        value=value,
        inline=False
    )


def add_proofs(embed, attachments):

    links = []

    for attachment in attachments:

        if attachment is not None:

            filename = discord.utils.escape_markdown(
                attachment.filename
            )

            links.append(
                f"[{filename}]({attachment.url})"
            )

    if links:

        embed.add_field(
            name="Proof / Evidence",
            value="\n".join(links)[:1024],
            inline=False
        )


async def get_channel(channel_id):

    channel = bot.get_channel(channel_id)

    if channel is None:

        try:
            channel = await bot.fetch_channel(channel_id)

        except discord.HTTPException as error:
            print(f"Channel lookup failed: {error}")
            return None

    return channel


async def send_channel_message(guild, channel_id, embed):

    channel = guild.get_channel(channel_id)

    if channel is None:
        channel = await get_channel(channel_id)

    if channel is None:
        return False

    try:
        await channel.send(embed=embed)
        return True

    except discord.HTTPException as error:
        print(f"Message failed in {channel_id}: {error}")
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
    public_channel,
    log_channel,
    public_embed,
    log_embed,
    user_id,
    dm_embed
):

    public_sent = await send_channel_message(
        guild, public_channel, public_embed
    )

    log_sent = await send_channel_message(
        guild, log_channel, log_embed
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


async def log_action(message):

    channel = await get_channel(LOG_CHANNEL)

    if channel:

        try:
            await channel.send(message)

        except discord.HTTPException as error:
            print(f"Log failed: {error}")


async def get_role(guild, role_id):

    role = guild.get_role(role_id)

    if role is None:
        raise ValueError(f"Role {role_id} not found.")

    return role


def allowed_training():

    async def predicate(interaction):

        if interaction.guild is None:
            return False

        if not isinstance(interaction.user, discord.Member):
            return False

        return (
            interaction.user.guild_permissions.administrator
            or has_access(interaction, TRAINING_TEAM)
        )

    return app_commands.check(predicate)


# ==========================================
# COMMAND REMOVAL CONFIRMATION BUTTON
# ==========================================

class CommandRemovalView(discord.ui.View):

    def __init__(self, confirmed=False):
        super().__init__(timeout=None)

        if confirmed:
            for item in self.children:
                if isinstance(item, discord.ui.Button):
                    item.disabled = True
                    item.label = "Removal Confirmed"

    @discord.ui.button(
        label="Confirm Removal",
        style=discord.ButtonStyle.success,
        custom_id="rrp:confirm_command_removal"
    )
    async def confirm_removal(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        if not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "You cannot use this button.",
                ephemeral=True
            )

        if not any(
            role.id == FOUNDERSHIP_ROLE
            for role in interaction.user.roles
        ):
            return await interaction.response.send_message(
                "Only Foundership can confirm this removal.",
                ephemeral=True
            )

        message = interaction.message

        if message is None or not message.embeds:
            return await interaction.response.send_message(
                "The announcement could not be found.",
                ephemeral=True
            )

        embed = message.embeds[0]

        if embed.title == "COMMAND REMOVAL CONFIRMED":
            return await interaction.response.send_message(
                "This command removal has already been confirmed.",
                ephemeral=True
            )

        embed.title = "COMMAND REMOVAL CONFIRMED"
        embed.colour = GREEN

        embed.add_field(
            name="Confirmed By",
            value=interaction.user.mention,
            inline=False
        )

        embed.timestamp = datetime.now(timezone.utc)

        updated_view = CommandRemovalView(confirmed=True)

        await interaction.response.edit_message(
            embed=embed,
            view=updated_view
        )


# ==========================================
# RETIREMENT CONFIRMATION BUTTON
# ==========================================

class RetirementConfirmView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Confirm Retirement",
        style=discord.ButtonStyle.success,
        custom_id="rrp:retirement_confirm"
    )
    async def confirm_retirement(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        if not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "This button can only be used in the server.",
                ephemeral=True
            )

        has_confirmation_role = any(
            role.id == RETIREMENT_PING_ROLE
            for role in interaction.user.roles
        )

        if not has_confirmation_role:
            return await interaction.response.send_message(
                "You do not have permission to confirm this retirement.",
                ephemeral=True
            )

        message = interaction.message

        if message is None:
            return await interaction.response.send_message(
                "Could not find the retirement request.",
                ephemeral=True
            )

        if message.id in confirmed_retirement_messages:
            return await interaction.response.send_message(
                "This retirement has already been confirmed.",
                ephemeral=True
            )

        if not message.embeds:
            return await interaction.response.send_message(
                "The retirement request embed could not be found.",
                ephemeral=True
            )

        confirmed_retirement_messages.add(message.id)

        await interaction.response.defer()

        try:

            updated_embed = message.embeds[0].copy()

            updated_embed.add_field(
                name="Confirmation Status",
                value="Confirmed",
                inline=False
            )

            updated_embed.add_field(
                name="Confirmed By",
                value=interaction.user.mention,
                inline=False
            )

            updated_embed.timestamp = datetime.now(timezone.utc)

            for item in self.children:
                if isinstance(item, discord.ui.Button):
                    item.disabled = True
                    item.label = "Retirement Confirmed"

            await interaction.edit_original_response(
                content=message.content,
                embed=updated_embed,
                view=self
            )

            await interaction.followup.send(
                f"Retirement request confirmed by {interaction.user.mention}.",
                allowed_mentions=discord.AllowedMentions.none()
            )

            log_embed = make_embed(
                "RETIREMENT CONFIRMED",
                GREEN,
                "A retirement command-removal request has been confirmed."
            )

            add_field(
                log_embed,
                "Confirmed By",
                interaction.user.mention
            )

            add_field(
                log_embed,
                "Confirmation Message",
                message.jump_url
            )

            await send_channel_message(
                interaction.guild,
                RETIREMENT_LOG_CHANNEL,
                log_embed
            )

        except discord.HTTPException as error:

            confirmed_retirement_messages.discard(message.id)

            print(f"Retirement confirmation failed: {error}")

            for item in self.children:
                if isinstance(item, discord.ui.Button):
                    item.disabled = False
                    item.label = "Confirm Retirement"

            try:
                await interaction.followup.send(
                    "Confirmation could not be completed. Please try again.",
                    ephemeral=True
                )
            except discord.HTTPException:
                pass


# ==========================================
# SERVER ANNOUNCEMENT BUTTONS
# ==========================================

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
    async def copy_server_code(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        await interaction.response.send_message(
            f"Server Code:\n```{SERVER_CODE}```\n"
            "You can copy the code above.",
            ephemeral=True
        )


# ==========================================
# 1. BLACKLIST USER
# ==========================================

@bot.tree.command(
    name="blacklist-user",
    description="Blacklist a Discord user."
)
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

    if not has_access(interaction, BLACKLIST_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    public_embed = make_embed(
        "USER BLACKLIST",
        RED,
        "A user has been blacklisted from RRP."
    )

    log_embed = make_embed(
        "USER BLACKLIST | STAFF RECORD",
        RED
    )

    for embed in [public_embed, log_embed]:

        add_field(embed, "Discord Username", discord_username)
        add_field(embed, "Display Name", display_name)
        add_field(embed, "Discord ID", discord_id)
        add_field(embed, "Roblox Display Name", roblox_display_name)
        add_field(embed, "Roblox Username", roblox_username)
        add_field(embed, "Roblox ID", roblox_id)
        add_field(embed, "Reason", reason)

    add_field(log_embed, "Blacklisted By", interaction.user.mention)

    proofs = [proof1, proof2, proof3, proof4, proof5]

    add_proofs(public_embed, proofs)
    add_proofs(log_embed, proofs)

    dm_embed = make_embed(
        "BLACKLIST NOTICE",
        RED,
        "You have been blacklisted from RRP."
    )

    add_field(dm_embed, "Reason", reason)

    await interaction.response.defer(ephemeral=True)

    results = await send_notifications(
        interaction.guild,
        BLACKLIST_PUBLIC_CHANNEL,
        BLACKLIST_LOG_CHANNEL,
        public_embed,
        log_embed,
        discord_id,
        dm_embed
    )

    await interaction.followup.send(
        notification_result(*results),
        ephemeral=True
    )


# ==========================================
# 2. BLACKLIST SERVER
# ==========================================

@bot.tree.command(
    name="blacklist-server",
    description="Blacklist a Discord server."
)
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

    if not has_access(interaction, BLACKLIST_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    public_embed = make_embed(
        "SERVER BLACKLIST",
        RED,
        "A Discord server has been blacklisted from RRP."
    )

    log_embed = make_embed(
        "SERVER BLACKLIST | STAFF RECORD",
        RED
    )

    for embed in [public_embed, log_embed]:

        add_field(embed, "Discord Server Name", discord_server_name)
        add_field(embed, "Discord Server ID", discord_server_id)
        add_field(embed, "Discord Owner Username", discord_owner_username)
        add_field(embed, "Discord Owner ID", discord_owner_id)
        add_field(embed, "Roblox Server Name", roblox_server_name)
        add_field(embed, "Roblox Owner Display Name", roblox_owner_display_name)
        add_field(embed, "Roblox Owner Username", roblox_owner_username)
        add_field(embed, "Roblox Owner ID", roblox_owner_id)
        add_field(embed, "Reason", reason)

    add_field(log_embed, "Blacklisted By", interaction.user.mention)

    proofs = [proof1, proof2, proof3, proof4, proof5]

    add_proofs(public_embed, proofs)
    add_proofs(log_embed, proofs)

    dm_embed = make_embed(
        "SERVER BLACKLIST NOTICE",
        RED,
        "Your Discord server has been blacklisted from RRP."
    )

    add_field(dm_embed, "Server", discord_server_name)
    add_field(dm_embed, "Reason", reason)

    await interaction.response.defer(ephemeral=True)

    results = await send_notifications(
        interaction.guild,
        BLACKLIST_PUBLIC_CHANNEL,
        BLACKLIST_LOG_CHANNEL,
        public_embed,
        log_embed,
        discord_owner_id,
        dm_embed
    )

    await interaction.followup.send(
        notification_result(*results),
        ephemeral=True
    )


# ==========================================
# 3. TRAINING WARNING
# ==========================================

@bot.tree.command(
    name="training-warning",
    description="Issue a training warning to a staff member."
)
@app_commands.guild_only()
@app_commands.describe(
    member="Staff member receiving the warning",
    reason="Reason for the warning"
)
async def training_warning(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str
):

    if not has_access(interaction, TRAINING_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    role = interaction.guild.get_role(TRAINING_WARNING_ROLE)

    if role is None:
        return await interaction.response.send_message(
            "Training warning role was not found.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    try:

        await member.add_roles(
            role,
            reason=f"Training warning by {interaction.user}"
        )

    except discord.HTTPException as error:
        return await interaction.followup.send(
            f"Could not give the warning role: {error}",
            ephemeral=True
        )

    public_embed = make_embed(
        "TRAINING WARNING",
        ORANGE,
        f"{member.mention} has received a training warning."
    )

    log_embed = make_embed(
        "TRAINING WARNING | STAFF RECORD",
        ORANGE
    )

    for embed in [public_embed, log_embed]:
        add_field(embed, "Staff Member", member.mention)
        add_field(embed, "Staff ID", member.id)
        add_field(embed, "Reason", reason)

    add_field(log_embed, "Issued By", interaction.user.mention)

    dm_embed = make_embed(
        "TRAINING WARNING",
        ORANGE,
        "You have received a training warning."
    )

    add_field(dm_embed, "Reason", reason)

    results = await send_notifications(
        interaction.guild,
        TRAINING_PUBLIC_CHANNEL,
        TRAINING_LOG_CHANNEL,
        public_embed,
        log_embed,
        member.id,
        dm_embed
    )

    await interaction.followup.send(
        notification_result(*results),
        ephemeral=True
    )


# ==========================================
# 4. TRAINING REMOVAL
# ==========================================

@bot.tree.command(
    name="training-removal",
    description="Remove a staff member from training."
)
@app_commands.guild_only()
@app_commands.describe(
    member="Staff member being removed",
    reason="Reason for removal"
)
async def training_removal(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str
):

    if not has_access(interaction, TRAINING_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    training_role = interaction.guild.get_role(STAFF_ON_TRAINING)
    community_role = interaction.guild.get_role(COMMUNITY_MEMBER)

    if training_role is None or community_role is None:
        return await interaction.response.send_message(
            "A required role was not found.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    try:

        if training_role in member.roles:
            await member.remove_roles(
                training_role,
                reason=f"Training removal by {interaction.user}"
            )

        if community_role not in member.roles:
            await member.add_roles(
                community_role,
                reason=f"Training removal by {interaction.user}"
            )

    except discord.HTTPException as error:
        return await interaction.followup.send(
            f"Could not update the member's roles: {error}",
            ephemeral=True
        )

    public_embed = make_embed(
        "TRAINING REMOVAL",
        ORANGE,
        f"{member.mention} has been removed from staff training."
    )

    log_embed = make_embed(
        "TRAINING REMOVAL | STAFF RECORD",
        ORANGE
    )

    for embed in [public_embed, log_embed]:
        add_field(embed, "Staff Member", member.mention)
        add_field(embed, "Staff ID", member.id)
        add_field(embed, "Reason", reason)

    add_field(log_embed, "Removed By", interaction.user.mention)

    dm_embed = make_embed(
        "TRAINING REMOVAL",
        ORANGE,
        "You have been removed from staff training."
    )

    add_field(dm_embed, "Reason", reason)

    results = await send_notifications(
        interaction.guild,
        TRAINING_PUBLIC_CHANNEL,
        TRAINING_LOG_CHANNEL,
        public_embed,
        log_embed,
        member.id,
        dm_embed
    )

    await interaction.followup.send(
        notification_result(*results),
        ephemeral=True
    )


# ==========================================
# 5. TRAINING ANNOUNCEMENT
# ==========================================

@bot.tree.command(
    name="training-announcement",
    description="Announce a new training session."
)
@app_commands.guild_only()
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    age_group="Age group for this training"
)
@allowed_training()
async def training_announcement(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    age_group: str
):

    await interaction.response.defer(ephemeral=True)

    channel = await get_channel(ANNOUNCEMENT_CHANNEL)

    if channel is None:
        return await interaction.followup.send(
            "Announcement channel not found.",
            ephemeral=True
        )

    embed = discord.Embed(
        title="Training Announcement",
        description="A new training session is available!",
        color=BLUE
    )

    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Age Group", value=age_group)
    embed.set_footer(text="RRP Training Department")

    message = await channel.send(
        content=f"<@&{STAFF_ON_TRAINING}>",
        embed=embed,
        allowed_mentions=discord.AllowedMentions(roles=True)
    )

    thread = await message.create_thread(
        name=f"Training - {host.display_name}"
    )

    await log_action(
        f"Training announced by {interaction.user.mention}. "
        f"Host: {host.mention} | Co-host: {co_host.mention}"
    )

    await interaction.followup.send(
        f"Announcement posted: {message.jump_url}\n"
        f"Thread created: {thread.mention}",
        ephemeral=True
    )


# ==========================================
# 6. TRAINING CANCELLED
# ==========================================

@bot.tree.command(
    name="training-cancelled",
    description="Cancel a training session."
)
@app_commands.guild_only()
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    reason="Reason for cancellation",
    note="Additional note"
)
@allowed_training()
async def training_cancelled(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    reason: str,
    note: str
):

    if not isinstance(interaction.channel, discord.Thread):
        return await interaction.response.send_message(
            "Use this command inside the training thread.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(
        title="Training Cancelled",
        color=RED
    )

    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Reason", value=reason, inline=False)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)

    await interaction.channel.edit(
        locked=True,
        archived=True
    )

    await log_action(
        f"Training cancelled by {interaction.user.mention}."
    )

    await interaction.followup.send(
        "Training cancelled and thread locked.",
        ephemeral=True
    )


# ==========================================
# 7. TRAINING COMPLETE
# ==========================================

@bot.tree.command(
    name="training-complete",
    description="Mark a training session as complete."
)
@app_commands.guild_only()
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    note="Additional note"
)
@allowed_training()
async def training_complete(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    note: str
):

    if not isinstance(interaction.channel, discord.Thread):
        return await interaction.response.send_message(
            "Use this command inside the training thread.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(
        title="Training Completed",
        color=GREEN
    )

    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Trainee", value=trainee.mention)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)

    await interaction.channel.edit(
        locked=True,
        archived=True
    )

    await log_action(
        f"Training completed by {interaction.user.mention}."
    )

    await interaction.followup.send(
        "Training completed and thread locked.",
        ephemeral=True
    )


# ==========================================
# TRAINING RESULT HELPER
# ==========================================

async def training_result(
    interaction,
    host,
    co_host,
    trainee,
    result,
    note,
    passed
):

    await interaction.response.defer(ephemeral=True)

    guild = interaction.guild

    try:

        staff_training = await get_role(guild, STAFF_ON_TRAINING)
        staff_team = await get_role(guild, STAFF_TEAM)
        junior_mod = await get_role(guild, JUNIOR_MODERATOR)
        community = await get_role(guild, COMMUNITY_MEMBER)

        if passed:

            await trainee.remove_roles(
                staff_training,
                reason="Training passed"
            )

            await trainee.add_roles(
                staff_team,
                junior_mod,
                reason="Training passed"
            )

            title = "Training Passed"
            color = GREEN

            role_message = (
                "Staff Team and Junior Moderator roles granted."
            )

            dm_message = (
                "Congratulations!\n"
                "You have successfully passed your training!\n"
                "You have been promoted to Junior Moderator.\n"
                "Make sure to read all staff rules and regulations.\n"
                "We wish you the best of luck in your new role!"
            )

        else:

            await trainee.remove_roles(
                staff_training,
                reason="Training failed"
            )

            await trainee.add_roles(
                community,
                reason="Training failed"
            )

            title = "Training Failed"
            color = RED

            role_message = "Community Member role granted."

            dm_message = (
                "Training Results\n"
                "Unfortunately, you did not pass your training.\n"
                "Your Staff on Training role has been removed.\n"
                "You have been assigned the Community Member role.\n"
                "Thank you for your time and effort!"
            )

    except (discord.HTTPException, ValueError) as error:

        return await interaction.followup.send(
            f"Could not update trainee roles: {error}",
            ephemeral=True
        )

    try:

        await trainee.send(dm_message)
        print(f"DM successfully sent to {trainee}.")

    except discord.HTTPException as error:
        print(f"Could not DM trainee: {error}")

    embed = discord.Embed(
        title=title,
        color=color
    )

    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Trainee", value=trainee.mention)
    embed.add_field(name="Result", value=result, inline=False)
    embed.add_field(name="Note", value=note, inline=False)
    embed.set_footer(text=role_message)

    channel = await get_channel(RESULTS_CHANNEL)

    if channel is None:
        return await interaction.followup.send(
            "Roles updated, but the results channel was not found.",
            ephemeral=True
        )

    await channel.send(embed=embed)

    await log_action(
        f"{title} | Trainee: {trainee.mention} | "
        f"Processed by: {interaction.user.mention}"
    )

    await interaction.followup.send(
        f"{title}. {role_message}",
        ephemeral=True
    )


# ==========================================
# 8. TRAINING PASSED
# ==========================================

@bot.tree.command(
    name="training-passed",
    description="Record a trainee as passed."
)
@app_commands.guild_only()
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    result="Training result",
    note="Additional note"
)
@allowed_training()
async def training_passed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):

    await training_result(
        interaction,
        host,
        co_host,
        trainee,
        result,
        note,
        True
    )


# ==========================================
# 9. TRAINING FAILED
# ==========================================

@bot.tree.command(
    name="training-failed",
    description="Record a trainee as failed."
)
@app_commands.guild_only()
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    result="Training result",
    note="Additional note"
)
@allowed_training()
async def training_failed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):

    await training_result(
        interaction,
        host,
        co_host,
        trainee,
        result,
        note,
        False
    )


# ==========================================
# 10. COMMAND REMOVAL
# ==========================================

@bot.tree.command(
    name="command-removal",
    description="Announce the removal of an in-game command."
)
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

    if not has_access(interaction, COMMAND_REMOVAL_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    embed = make_embed(
        "COMMAND REMOVAL",
        RED,
        "An in-game command removal has been requested."
    )

    add_field(embed, "Discord Member", member.mention)
    add_field(embed, "Discord Username", user_name)
    add_field(embed, "Discord ID", user_id)
    add_field(embed, "Roblox Display Name", roblox_display_name)
    add_field(embed, "Roblox Username", roblox_username)
    add_field(embed, "Roblox ID", roblox_id)
    add_field(embed, "Reason", reason)
    add_field(embed, "Requested By", interaction.user.mention)

    try:

        await interaction.channel.send(
            content=f"<@&{FOUNDERSHIP_ROLE}>",
            embed=embed,
            view=CommandRemovalView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )

    except discord.HTTPException as error:

        return await interaction.followup.send(
            f"Could not send the command removal announcement: {error}",
            ephemeral=True
        )

    await interaction.followup.send(
        "Command removal announcement successfully posted.",
        ephemeral=True
    )


# ==========================================
# 11. RETIREMENT
# ==========================================

@bot.tree.command(
    name="retirement",
    description="Announce a staff member's retirement."
)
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

    if not isinstance(interaction.user, discord.Member):
        return await interaction.response.send_message(
            "This command can only be used in the server.",
            ephemeral=True
        )

    if not (
        interaction.user.guild_permissions.administrator
        or any(
            role.id == RETIREMENT_PERMISSION
            for role in interaction.user.roles
        )
    ):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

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

    # PUBLIC RETIREMENT ANNOUNCEMENT

    public_embed = make_embed(
        "STAFF RETIREMENT",
        PURPLE,
        f"{member.mention} has officially retired from RRP."
    )

    for name, value in details:
        add_field(public_embed, name, value)

    # COMMAND REMOVAL REQUEST

    request_embed = make_embed(
        "RETIREMENT | COMMAND REMOVAL REQUEST",
        PURPLE,
        (
            f"A staff member has officially retired from RRP.\n\n"
            f"Please process the required role and command removals "
            f"for {member.mention}."
        )
    )

    for name, value in details:
        add_field(request_embed, name, value)

    add_field(
        request_embed,
        "Required Actions",
        (
            "1. Remove the member's staff roles.\n"
            "2. Remove their staff commands and permissions.\n"
            "3. Update the staff records.\n"
            "4. Confirm once the removal process is complete."
        )
    )

    add_field(
        request_embed,
        "Processed By",
        interaction.user.mention
    )

    # STAFF LOG

    log_embed = make_embed(
        "RETIREMENT | STAFF RECORD",
        PURPLE
    )

    add_field(log_embed, "Retiring Member", member.mention)

    for name, value in details:
        add_field(log_embed, name, value)

    add_field(
        log_embed,
        "Processed By",
        interaction.user.mention
    )

    # DM TO RETIRING MEMBER

    dm_embed = make_embed(
        "RETIREMENT CONFIRMATION",
        PURPLE,
        "Your retirement from RRP has been announced."
    )

    add_field(dm_embed, "Staff Rank", rank)
    add_field(dm_embed, "Retirement Date", retired_day)
    add_field(dm_embed, "Reason", reason)
    add_field(dm_embed, "Tributes", tributes)

    # SEND PUBLIC ANNOUNCEMENT

    public_sent = await send_channel_message(
        interaction.guild,
        RETIREMENT_PUBLIC_CHANNEL,
        public_embed
    )

    # SEND STAFF LOG

    log_sent = await send_channel_message(
        interaction.guild,
        RETIREMENT_LOG_CHANNEL,
        log_embed
    )

    # SEND DM

    dm_sent = await send_dm(
        member.id,
        dm_embed
    )

    # SEND RETIREMENT REQUEST WITH CONFIRMATION BUTTON

    request_sent = False

    request_channel = await get_channel(
        RETIREMENT_REQUEST_CHANNEL
    )

    if request_channel:

        try:

            await request_channel.send(
                content=f"<@&{RETIREMENT_PING_ROLE}>",
                embed=request_embed,
                view=RetirementConfirmView(),
                allowed_mentions=discord.AllowedMentions(
                    roles=True
                )
            )

            request_sent = True

        except discord.HTTPException as error:
            print(f"Retirement request failed: {error}")

    await interaction.followup.send(
        "**Retirement announcement processed.**\n"
        f"Public announcement: {'Sent' if public_sent else 'Failed'}\n"
        f"Command removal request: {'Sent' if request_sent else 'Failed'}\n"
        f"Staff log: {'Sent' if log_sent else 'Failed'}\n"
        f"DM: {'Sent' if dm_sent else 'Failed'}",
        ephemeral=True
    )


# ==========================================
# 12. SERVER STARTUP
# ==========================================

@bot.tree.command(
    name="server-startup",
    description="Announce that the RRP server is starting."
)
@app_commands.guild_only()
async def server_startup(interaction: discord.Interaction):

    if not has_access(interaction, SERVER_ANNOUNCEMENT_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    channel = await get_channel(SERVER_ANNOUNCEMENT_CHANNEL)

    if channel is None:
        return await interaction.followup.send(
            "Server announcement channel not found.",
            ephemeral=True
        )

    embed = make_embed(
        "🚨 SERVER STARTUP",
        GREEN,
        "The RRP server is starting! Join us in-game."
    )

    add_field(embed, "Server Name", SERVER_NAME)
    add_field(embed, "Server Owner", SERVER_OWNER_NAME)
    add_field(embed, "Server Code", f"`{SERVER_CODE}`")

    try:

        message = await channel.send(
            content=f"<@&{SERVER_PING_ROLE}>",
            embed=embed,
            view=ServerAnnouncementView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )

    except discord.HTTPException as error:
        return await interaction.followup.send(
            f"Could not send startup announcement: {error}",
            ephemeral=True
        )

    await interaction.followup.send(
        f"Server startup announcement sent!\n{message.jump_url}",
        ephemeral=True
    )


# ==========================================
# 13. SERVER STATUS
# ==========================================

@bot.tree.command(
    name="server-status",
    description="Announce the current RRP server status."
)
@app_commands.guild_only()
@app_commands.describe(
    player_count="Current number of players in the server"
)
async def server_status(
    interaction: discord.Interaction,
    player_count: app_commands.Range[int, 0, 100000]
):

    if not has_access(interaction, SERVER_ANNOUNCEMENT_PERMISSION):
        return await interaction.response.send_message(
            "You do not have permission to use this command.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    channel = await get_channel(SERVER_ANNOUNCEMENT_CHANNEL)

    if channel is None:
        return await interaction.followup.send(
            "Server announcement channel not found.",
            ephemeral=True
        )

    embed = make_embed(
        "📊 SERVER STATUS",
        BLUE,
        "Here is the latest RRP server status."
    )

    add_field(embed, "Server Name", SERVER_NAME)
    add_field(embed, "Server Owner", SERVER_OWNER_NAME)
    add_field(embed, "Player Count", f"{player_count} players")
    add_field(embed, "Server Code", f"`{SERVER_CODE}`")

    try:

        message = await channel.send(
            content=f"<@&{SERVER_PING_ROLE}>",
            embed=embed,
            view=ServerAnnouncementView(),
            allowed_mentions=discord.AllowedMentions(roles=True)
        )

    except discord.HTTPException as error:
        return await interaction.followup.send(
            f"Could not send server status: {error}",
            ephemeral=True
        )

    await interaction.followup.send(
        f"Server status announcement sent!\n{message.jump_url}",
        ephemeral=True
    )


# ==========================================
# BOT STARTUP
# ==========================================

@bot.event
async def on_ready():

    global views_registered

    if not views_registered:

        bot.add_view(CommandRemovalView())
        bot.add_view(RetirementConfirmView())
        bot.add_view(ServerAnnouncementView())

        views_registered = True

    try:

        synced = await bot.tree.sync()

        print(f"Synced {len(synced)} commands.")

    except Exception as error:

        print(f"Command sync failed: {error}")

    print(f"Logged in as {bot.user}")
    print("RRP Combined Bot is ready!")


# ==========================================
# START BOT
# ==========================================

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing!")

bot.run(TOKEN)
