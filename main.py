
import os
import discord
from discord import app_commands

TOKEN = os.getenv("DISCORD_TOKEN")

# RRP Configuration
STAFF_ON_TRAINING = 1563964877368852610
STAFF_TEAM = 1563964877368852608
JUNIOR_MODERATOR = 1563964877385760900
COMMUNITY_MEMBER = 1563964877368852603
TRAINING_TEAM = 1564262737331232788

ANNOUNCEMENT_CHANNEL = 1563964878811570204
RESULTS_CHANNEL = 1574040892677824553
LOG_CHANNEL = 1582890767058206751

intents = discord.Intents.default()
bot = discord.Client(intents=intents)
tree = app_commands.CommandTree(bot)


def allowed():
    async def predicate(interaction: discord.Interaction):
        if interaction.guild is None:
            return False

        is_admin = interaction.user.guild_permissions.administrator
        is_trainer = any(
            role.id == TRAINING_TEAM
            for role in interaction.user.roles
        )

        return is_admin or is_trainer

    return app_commands.check(predicate)


async def log_action(message):
    channel = bot.get_channel(LOG_CHANNEL)
    if channel:
        await channel.send(message)


async def get_role(guild, role_id):
    role = guild.get_role(role_id)
    if role is None:
        raise ValueError(f"Role {role_id} not found.")
    return role


async def get_text_channel(channel_id):
    channel = bot.get_channel(channel_id)
    if channel is None:
        raise ValueError(f"Channel {channel_id} not found.")
    return channel


@tree.command(
    name="training-announcement",
    description="Announce a new training session"
)
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    age_group="Age group for this training"
)
@allowed()
async def training_announcement(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    age_group: str
):
    await interaction.response.defer(ephemeral=True)

    channel = await get_text_channel(ANNOUNCEMENT_CHANNEL)

    embed = discord.Embed(
        title="Training Announcement",
        description="A new training session is available!",
        color=discord.Color.blue()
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


@tree.command(
    name="training-cancelled",
    description="Cancel a training session"
)
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    reason="Reason for cancellation",
    note="Additional note"
)
@allowed()
async def training_cancelled(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    reason: str,
    note: str
):
    if not isinstance(interaction.channel, discord.Thread):
        await interaction.response.send_message(
            "Use this command inside the training thread.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(
        title="Training Cancelled",
        color=discord.Color.red()
    )
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Reason", value=reason, inline=False)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)

    await interaction.channel.edit(locked=True, archived=True)

    await log_action(
        f"Training cancelled by {interaction.user.mention}."
    )

    await interaction.followup.send(
        "Training cancelled and thread locked.",
        ephemeral=True
    )


@tree.command(
    name="training-complete",
    description="Mark a training session as complete"
)
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    note="Additional note"
)
@allowed()
async def training_complete(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    note: str
):
    if not isinstance(interaction.channel, discord.Thread):
        await interaction.response.send_message(
            "Use this command inside the training thread.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(
        title="Training Completed",
        color=discord.Color.green()
    )
    embed.add_field(name="Host", value=host.mention)
    embed.add_field(name="Co-host", value=co_host.mention)
    embed.add_field(name="Trainee", value=trainee.mention)
    embed.add_field(name="Note", value=note, inline=False)

    await interaction.channel.send(embed=embed)

    await interaction.channel.edit(locked=True, archived=True)

    await log_action(
        f"Training completed by {interaction.user.mention}."
    )

    await interaction.followup.send(
        "Training completed and thread locked.",
        ephemeral=True
    )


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
        color = discord.Color.green()
        role_message = "Staff Team and Junior Moderator roles granted."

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
        color = discord.Color.red()
        role_message = "Community Member role granted."

        dm_message = (
            "Training Results\n"
            "Unfortunately, you did not pass your training.\n"
            "Your Staff on Training role has been removed.\n"
            "You have been assigned the Community Member role.\n"
            "Thank you for your time and effort!"
        )

    # Send automatic DM to trainee
    try:
        await trainee.send(dm_message)
        print(f"DM successfully sent to {trainee}.")
    except discord.Forbidden:
        print(f"Could not DM trainee: {trainee}")
    except discord.HTTPException as error:
        print(f"DM failed: {error}")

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

    channel = await get_text_channel(RESULTS_CHANNEL)
    await channel.send(embed=embed)

    await log_action(
        f"{title} | Trainee: {trainee.mention} | "
        f"Processed by: {interaction.user.mention}"
    )

    await interaction.followup.send(
        f"{title}. {role_message}",
        ephemeral=True
    )


@tree.command(
    name="training-passed",
    description="Record a trainee as passed"
)
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    result="Training result",
    note="Additional note"
)
@allowed()
async def training_passed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):
    await training_result(
        interaction, host, co_host, trainee,
        result, note, True
    )


@tree.command(
    name="training-failed",
    description="Record a trainee as failed"
)
@app_commands.describe(
    host="Training host",
    co_host="Training co-host",
    trainee="Trainee",
    result="Training result",
    note="Additional note"
)
@allowed()
async def training_failed(
    interaction: discord.Interaction,
    host: discord.Member,
    co_host: discord.Member,
    trainee: discord.Member,
    result: str,
    note: str
):
    await training_result(
        interaction, host, co_host, trainee,
        result, note, False
    )


@bot.event
async def on_ready():
    await tree.sync()
    print(f"Logged in as {bot.user}")
    print("RRP Training Bot is ready!")


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing.")

bot.run(TOKEN)
