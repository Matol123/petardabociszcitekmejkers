import discord
from discord import app_commands
from discord.ext import commands, tasks
import json
import os

TOKEN = "token123"
GUILD_ID = 1404685817938444329  # ID serwera
ROLE_ID = 1404685817942773844   # ID roli do nadania
DATA_FILE = "invites.json"

# Powitanie
WELCOME_CHANNEL_ID = 1404685821998796849  # ID kanału powitalnego
WELCOME_IMAGE_PATH = "welcome.png"  # plik graficzny w folderze bota

intents = discord.Intents.default()
intents.members = True
intents.guilds = True
intents.invites = True

bot = commands.Bot(command_prefix="!", intents=intents)

invite_cache = {}

if os.path.exists(DATA_FILE):
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        invites_data = json.load(f)
else:
    invites_data = {}

def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(invites_data, f, indent=4, ensure_ascii=False)

@bot.event
async def on_ready():
    print(f"Zalogowano jako {bot.user}")
    for guild in bot.guilds:
        invites = await guild.invites()
        invite_cache[guild.id] = invites
    try:
        synced = await bot.tree.sync(guild=discord.Object(id=GUILD_ID))
        print(f"Zsynchronizowano {len(synced)} komend.")
    except Exception as e:
        print(f"Błąd synchronizacji komend: {e}")
    check_roles.start()

@bot.event
async def on_invite_create(invite):
    invite_cache[invite.guild.id] = await invite.guild.invites()

@bot.event
async def on_invite_delete(invite):
    invite_cache[invite.guild.id] = await invite.guild.invites()

@bot.event
async def on_member_join(member):
    guild = member.guild
    before_invites = invite_cache.get(guild.id, [])
    after_invites = await guild.invites()

    used_invite = None
    for before in before_invites:
        for after in after_invites:
            if before.code == after.code and before.uses < after.uses:
                used_invite = after
                break

    if used_invite:
        inviter = used_invite.inviter
        print(f"{member} dołączył dzięki zaproszeniu {inviter}")

        guild_data = invites_data.get(str(guild.id), {})
        inviter_data = guild_data.get(str(inviter.id), [])
        inviter_data.append(member.id)
        guild_data[str(inviter.id)] = inviter_data
        invites_data[str(guild.id)] = guild_data
        save_data()

    invite_cache[guild.id] = after_invites

    # Powitanie z lokalnym plikiem
    channel = guild.get_channel(WELCOME_CHANNEL_ID)
    if channel and os.path.exists(WELCOME_IMAGE_PATH):
        member_count = len(guild.members)
        embed = discord.Embed(
            description=f"{member.mention}\n **Witaj na serwerze 🎉**\nJesteś naszym **{member_count}** członkiem!",
            color=discord.Color.yellow()
        )
        file = discord.File(WELCOME_IMAGE_PATH, filename="welcome.png")
        embed.set_image(url="attachment://welcome.png")
        await channel.send(embed=embed, file=file)

@bot.event
async def on_member_remove(member):
    guild_data = invites_data.get(str(member.guild.id), {})
    updated = False
    for inviter_id, invited_list in guild_data.items():
        if member.id in invited_list:
            invited_list.remove(member.id)
            updated = True
    if updated:
        save_data()

@bot.tree.command(name="odbierzrange", description="Odbierz swoją rangę po zdobyciu 3 zaproszeń.")
@app_commands.guilds(discord.Object(id=GUILD_ID))
async def odbierzrange(interaction: discord.Interaction):
    guild = interaction.guild
    member = interaction.user

    guild_data = invites_data.get(str(guild.id), {})
    inviter_data = guild_data.get(str(member.id), [])

    # Czyścimy martwe ID
    inviter_data = [uid for uid in inviter_data if guild.get_member(uid)]
    guild_data[str(member.id)] = inviter_data
    invites_data[str(guild.id)] = guild_data
    save_data()

    valid_invites_count = len(inviter_data)
    role = guild.get_role(ROLE_ID)

    if valid_invites_count >= 3:
        if role not in member.roles:
            await member.add_roles(role)
            await interaction.response.send_message("✅ Gratulacje! Otrzymałeś rangę!", ephemeral=True)
            try:
                await member.send("🎉 Gratulacje! Otrzymałeś rangę premium na serwerze!")
            except:
                print(f"Nie udało się wysłać DM do {member}")
        else:
            await interaction.response.send_message("ℹ️ Masz już tę rangę.", ephemeral=True)
    else:
        await interaction.response.send_message(
            f"❌ Nie spełniasz wymagań. Masz tylko {valid_invites_count}/3 aktywnych zaproszeń.",
            ephemeral=True
        )

@bot.tree.command(name="mojezaproszenia", description="Sprawdź ile osób zaprosiłeś na serwer.")
@app_commands.guilds(discord.Object(id=GUILD_ID))
async def mojezaproszenia(interaction: discord.Interaction):
    guild = interaction.guild
    member = interaction.user

    guild_data = invites_data.get(str(guild.id), {})
    inviter_data = guild_data.get(str(member.id), [])

    # Czyścimy martwe ID
    inviter_data = [uid for uid in inviter_data if guild.get_member(uid)]
    guild_data[str(member.id)] = inviter_data
    invites_data[str(guild.id)] = guild_data
    save_data()

    if not inviter_data:
        await interaction.response.send_message("📭 Nie zaprosiłeś jeszcze nikogo na serwer.", ephemeral=True)
        return

    active_members_names = [guild.get_member(uid).display_name for uid in inviter_data if guild.get_member(uid)]

    embed = discord.Embed(
        title=f"📊 Zaproszenia użytkownika {member.display_name}",
        color=discord.Color.blue()
    )
    embed.add_field(name="✅ Aktywne zaproszenia", value=str(len(inviter_data)), inline=True)
    embed.add_field(name="📦 Wszystkie zaproszenia", value=str(len(inviter_data)), inline=True)

    if active_members_names:
        embed.add_field(name="👥 Lista aktywnych osób", value="\n".join(active_members_names), inline=False)
    else:
        embed.add_field(name="👥 Lista aktywnych osób", value="Brak aktywnych zaproszonych.", inline=False)

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="topzapraszajacych", description="Ranking TOP 10 zapraszających.")
@app_commands.guilds(discord.Object(id=GUILD_ID))
async def topzapraszajacych(interaction: discord.Interaction):
    guild = interaction.guild
    guild_data = invites_data.get(str(guild.id), {})

    ranking = []
    for inviter_id, invited_list in guild_data.items():
        # Czyścimy martwe ID
        active_invites = [uid for uid in invited_list if guild.get_member(uid)]
        guild_data[inviter_id] = active_invites
        ranking.append((inviter_id, len(active_invites)))

    invites_data[str(guild.id)] = guild_data
    save_data()

    ranking.sort(key=lambda x: x[1], reverse=True)
    ranking = ranking[:10]

    if not ranking:
        await interaction.response.send_message("📭 Nikt jeszcze nikogo nie zaprosił.", ephemeral=True)
        return

    embed = discord.Embed(
        title="🏆 TOP 10 Zapraszających",
        color=discord.Color.gold()
    )

    for position, (inviter_id, count) in enumerate(ranking, start=1):
        member = guild.get_member(int(inviter_id))
        name = member.display_name if member else f"Użytkownik {inviter_id}"
        embed.add_field(name=f"{position}. {name}", value=f"✅ {count} aktywnych zaproszeń", inline=False)

    await interaction.response.send_message(embed=embed)

@tasks.loop(minutes=1)
async def check_roles():
    for guild in bot.guilds:
        guild_data = invites_data.get(str(guild.id), {})
        role = guild.get_role(ROLE_ID)
        for inviter_id, invited_list in guild_data.items():
            member = guild.get_member(int(inviter_id))
            if member and role in member.roles:
                active_invites = [uid for uid in invited_list if guild.get_member(uid)]
                if len(active_invites) < 3:
                    try:
                        await member.remove_roles(role)
                        await member.send("❌ Straciłeś rangę premium, ponieważ liczba Twoich aktywnych zaproszeń spadła poniżej 3.")
                    except:
                        print(f"Nie udało się wysłać DM lub zabrać rolę od {member}")
        invites_data[str(guild.id)] = {k: [uid for uid in v if guild.get_member(uid)] for k, v in guild_data.items()}
    save_data()

bot.run(TOKEN)
