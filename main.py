import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

import os
TOKEN = os.getenv("TOKEN")
DATA_FILE = "data.json"

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

PREMIUM_COLOR = discord.Color.from_rgb(212, 175, 55)  # gold
PREMIUM_EMOJI = "✦"
SUCCESS_EMOJI = "✅"
ERROR_EMOJI = "⛔"
INFO_EMOJI = "💎"
STATS_EMOJI = "📊"
PANEL_EMOJI = "🎛️"


# ---------------- DATA ----------------
def load_data():
    if not os.path.exists(DATA_FILE):
        return {
            "codes": {},
            "auto_delete_channels": [],
            "log_channel": None,
            "summary_channel": None,
            "stats": {
                "users": {},
                "codes": {}
            }
        }
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


data = load_data()


# ---------------- EMBEDS ----------------
def premium_embed(title: str, description: str, color: discord.Color = PREMIUM_COLOR):
    embed = discord.Embed(
        title=f"{PREMIUM_EMOJI} {title}",
        description=description,
        color=color
    )
    embed.set_footer(text="Premium Code System")
    embed.timestamp = datetime.utcnow()
    return embed


# ---------------- UTIL ----------------
async def process_code(interaction_or_msg, user, code):
    guild = interaction_or_msg.guild
    code_data = data["codes"].get(code)

    if not code_data:
        return

    # delete message if message-based
    if isinstance(interaction_or_msg, discord.Message):
        try:
            await interaction_or_msg.delete()
        except:
            pass

    # update stats
    data["stats"]["codes"][code] = data["stats"]["codes"].get(code, 0) + 1
    data["stats"]["users"][str(user.id)] = data["stats"]["users"].get(str(user.id), 0) + 1
    save_data(data)

    user_total = data["stats"]["users"][str(user.id)]
    code_total = data["stats"]["codes"][code]

    # visible feedback for interaction
    if isinstance(interaction_or_msg, discord.Interaction):
        try:
            await interaction_or_msg.response.send_message(
                embed=premium_embed(
                    "Code Accepted",
                    f"{SUCCESS_EMOJI} **{code}** has been accepted.\n"
                    f"{INFO_EMOJI} User: {user.mention}\n"
                    f"{STATS_EMOJI} Your total usage: **{user_total}**\n"
                    f"{STATS_EMOJI} Code total usage: **{code_total}**"
                )
            )
        except:
            pass

    # DM
    try:
        await user.send(code_data.get("dm", "Accepted."))
    except:
        pass

    # logging
    if data["log_channel"]:
        log_ch = guild.get_channel(data["log_channel"])
        if log_ch:
            await log_ch.send(
                embed=premium_embed(
                    "Code Used",
                    f"{INFO_EMOJI} **User:** {user.mention} (`{user.id}`)\n"
                    f"{INFO_EMOJI} **Code:** `{code}`\n"
                    f"{STATS_EMOJI} **User Total:** `{user_total}`\n"
                    f"{STATS_EMOJI} **Code Total:** `{code_total}`"
                )
            )

    # summary channel
    if data["summary_channel"]:
        summary_ch = guild.get_channel(data["summary_channel"])
        if summary_ch:
            await summary_ch.send(
                embed=premium_embed(
                    "Usage Summary",
                    f"{PANEL_EMOJI} **{user}** used `{code}`\n"
                    f"{STATS_EMOJI} User total: **{user_total}**\n"
                    f"{STATS_EMOJI} Code total: **{code_total}**"
                )
            )


# ---------------- EVENTS ----------------
@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Logged in as {bot.user} | Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"Sync error: {e}")
    print(f"Logged in as {bot.user}")


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # auto delete
    if message.channel.id in data["auto_delete_channels"]:
        try:
            await message.delete()
        except:
            pass
        return

    # trigger detection
    for code in data["codes"]:
        if code in message.content:
            await process_code(message, message.author, code)
            return

    await bot.process_commands(message)


# ---------------- PANEL ----------------
class CodeModal(discord.ui.Modal, title="Enter Code"):
    code = discord.ui.TextInput(
        label="Code",
        placeholder="Paste your code here...",
        required=True,
        max_length=100
    )

    async def on_submit(self, interaction: discord.Interaction):
        entered = self.code.value.strip()

        if entered in data["codes"]:
            await process_code(interaction, interaction.user, entered)
        else:
            await interaction.response.send_message(
                embed=premium_embed(
                    "Invalid Code",
                    f"{ERROR_EMOJI} That code does not exist."
                )
            )


class CodePanel(discord.ui.View):
    @discord.ui.button(
        label="Enter Code",
        style=discord.ButtonStyle.green,
        emoji="💠"
    )
    async def enter_code(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(CodeModal())


# ---------------- COMMANDS ----------------
@bot.tree.command(name="add")
async def add(interaction: discord.Interaction, code: str):
    if code in data["codes"]:
        await interaction.response.send_message(
            embed=premium_embed(
                "Code Exists",
                f"{ERROR_EMOJI} The code `{code}` already exists."
            )
        )
        return

    data["codes"][code] = {
        "ephemeral": "Accepted.",
        "dm": "Accepted."
    }
    save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Code Added",
            f"{SUCCESS_EMOJI} Added code `{code}` successfully."
        )
    )


@bot.tree.command(name="remove")
async def remove(interaction: discord.Interaction, code: str):
    if code not in data["codes"]:
        await interaction.response.send_message(
            embed=premium_embed(
                "Code Not Found",
                f"{ERROR_EMOJI} Code `{code}` does not exist."
            )
        )
        return

    data["codes"].pop(code, None)
    save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Code Removed",
            f"{SUCCESS_EMOJI} Removed code `{code}` successfully."
        )
    )


@bot.tree.command(name="set_message")
async def set_message(interaction: discord.Interaction, code: str, ephemeral: str, dm: str):
    if code not in data["codes"]:
        await interaction.response.send_message(
            embed=premium_embed(
                "Code Not Found",
                f"{ERROR_EMOJI} Code `{code}` does not exist."
            )
        )
        return

    data["codes"][code]["ephemeral"] = ephemeral
    data["codes"][code]["dm"] = dm
    save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Messages Updated",
            f"{SUCCESS_EMOJI} Updated messages for `{code}` successfully."
        )
    )


@bot.tree.command(name="set_auto_delete")
async def set_auto_delete(interaction: discord.Interaction, channel: discord.TextChannel):
    if channel.id not in data["auto_delete_channels"]:
        data["auto_delete_channels"].append(channel.id)
        save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Auto Delete Enabled",
            f"{SUCCESS_EMOJI} Auto delete enabled in {channel.mention}."
        )
    )


@bot.tree.command(name="set_log_channel")
async def set_log_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    data["log_channel"] = channel.id
    save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Log Channel Set",
            f"{SUCCESS_EMOJI} Log channel set to {channel.mention}."
        )
    )


@bot.tree.command(name="set_summary_channel")
async def set_summary_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    data["summary_channel"] = channel.id
    save_data(data)

    await interaction.response.send_message(
        embed=premium_embed(
            "Summary Channel Set",
            f"{SUCCESS_EMOJI} Summary channel set to {channel.mention}."
        )
    )


@bot.tree.command(name="panel")
async def panel(interaction: discord.Interaction):
    embed = premium_embed(
        "Code Panel",
        f"{PANEL_EMOJI} Click the button below to enter your code."
    )
    await interaction.channel.send(embed=embed, view=CodePanel())
    await interaction.response.send_message(
        embed=premium_embed(
            "Panel Sent",
            f"{SUCCESS_EMOJI} Code panel sent in {interaction.channel.mention}."
        )
    )


@bot.tree.command(name="stats")
async def stats(interaction: discord.Interaction, user: discord.User):
    total = data["stats"]["users"].get(str(user.id), 0)

    await interaction.response.send_message(
        embed=premium_embed(
            "User Stats",
            f"{STATS_EMOJI} **User:** {user.mention}\n"
            f"{STATS_EMOJI} **Total code uses:** `{total}`"
        )
    )


@bot.tree.command(name="help")
async def help_cmd(interaction: discord.Interaction):
    text = (
        f"{INFO_EMOJI} `/add <code>` → Add new code\n"
        f"{INFO_EMOJI} `/remove <code>` → Remove code\n"
        f"{INFO_EMOJI} `/set_message code:<code> ephemeral:<text> dm:<text>` → Set messages for a code\n"
        f"{INFO_EMOJI} `/set_auto_delete <channel>` → Auto delete messages in a channel\n"
        f"{INFO_EMOJI} `/set_log_channel <channel>` → Set log channel\n"
        f"{INFO_EMOJI} `/set_summary_channel <channel>` → Set summary channel\n"
        f"{INFO_EMOJI} `/panel` → Send code entry panel\n"
        f"{INFO_EMOJI} `/stats <user>` → View user usage"
    )

    await interaction.response.send_message(
        embed=premium_embed("Help", text)
    )


# ---------------- RUN ----------------
bot.run(TOKEN)