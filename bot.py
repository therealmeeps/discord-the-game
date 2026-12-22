import os
import random
import sqlite3
import time
import discord
from discord.ext import commands, tasks

NAME = "D I S C O R D THE GAME"
db = sqlite3.connect(os.getenv("DATABASE_PATH", "game.sqlite3"))
db.execute("CREATE TABLE IF NOT EXISTS players (guild INTEGER, player INTEGER, xp INTEGER DEFAULT 0, coins INTEGER DEFAULT 0, gear INTEGER DEFAULT 0, last INTEGER DEFAULT 0, PRIMARY KEY(guild, player))")
db.commit()

def player(g, p):
    db.execute("INSERT OR IGNORE INTO players(guild,player) VALUES (?,?)", (g,p))
    db.commit()
    return db.execute("SELECT xp,coins,gear,last FROM players WHERE guild=? AND player=?", (g,p)).fetchone()

def action(g,p,xp,coins):
    old = player(g,p)
    now = int(time.time())
    if now-old[3] < 30:
        return False
    with db:
        db.execute("UPDATE players SET xp=xp+?,coins=coins+?,last=? WHERE guild=? AND player=?", (xp,coins,now,g,p))
    return True

class Game(commands.Bot):
    async def setup_hook(self):
        await self.tree.sync()
        npc_turn.start()

bot = Game(command_prefix="!", intents=discord.Intents.default())

async def reply(i, title, body):
    await i.response.send_message(embed=discord.Embed(title=title,description=body,color=0x5865F2), allowed_mentions=discord.AllowedMentions.none())

@bot.tree.command(description="View all game commands")
@discord.app_commands.guild_only()
async def help(i: discord.Interaction):
    icons = {"play":"🎮","profile":"👤","explore":"🗺️","quest":"📜","battle":"⚔️","shop":"🛒","inventory":"🎒","competitor":"🤖","leaderboard":"🏆","help":"📖"}
    embed = discord.Embed(title=NAME + " | HELP", description="Enter the world, level up and compete against the autonomous player.", color=0x5865F2)
    for command in bot.tree.get_commands():
        embed.add_field(name=f"{icons.get(command.name, '🎯')} /{command.name}", value=command.description, inline=False)
    embed.set_footer(text="Explore • Battle • Level up")
    await i.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(description="Enter the Discord game")
@discord.app_commands.guild_only()
async def play(i: discord.Interaction):
    player(i.guild_id,i.user.id)
    await reply(i,NAME,"Welcome! Explore channels, complete quests and compete against the bot. Use /profile to see your progress.")

@bot.tree.command(description="View your character")
@discord.app_commands.guild_only()
async def profile(i: discord.Interaction):
    xp,c,g,_=player(i.guild_id,i.user.id)
    await reply(i,"Character profile",f"Level {1+xp//100} | XP: {xp} | Coins: {c} | Gear: {g}")

@bot.tree.command(description="Explore this channel's virtual territory")
@discord.app_commands.guild_only()
async def explore(i: discord.Interaction):
    xp,c=random.randint(10,25),random.randint(3,12)
    ok=action(i.guild_id,i.user.id,xp,c)
    await reply(i,"Territory exploration",f"Explored <#{i.channel_id}>! +{xp} XP, +{c} coins." if ok else "Rest for 30 seconds between actions.")

@bot.tree.command(description="Complete a randomized quest")
@discord.app_commands.guild_only()
async def quest(i: discord.Interaction):
    xp,c=random.randint(20,40),random.randint(5,15)
    ok=action(i.guild_id,i.user.id,xp,c)
    await reply(i,"Quest",f"Quest completed! +{xp} XP, +{c} coins." if ok else "Rest for 30 seconds between actions.")

@bot.tree.command(description="Battle the autonomous bot")
@discord.app_commands.guild_only()
async def battle(i: discord.Interaction):
    xp,c,g,_=player(i.guild_id,i.user.id)
    enemy=player(i.guild_id,0)
    win=random.randint(1,20)+min(10,g)>random.randint(1,20)+min(10,enemy[2])
    ok=action(i.guild_id,i.user.id,30 if win else 5,15 if win else 0)
    await reply(i,"Battle",("Victory! +30 XP and 15 coins." if win else "Defeat! +5 XP.") if ok else "Rest for 30 seconds between actions.")

@bot.tree.command(description="Buy a gear upgrade for 25 coins")
@discord.app_commands.guild_only()
async def shop(i: discord.Interaction):
    player(i.guild_id,i.user.id)
    with db:
        changed=db.execute("UPDATE players SET coins=coins-25,gear=gear+1 WHERE guild=? AND player=? AND coins>=25 AND gear<10",(i.guild_id,i.user.id)).rowcount
    await reply(i,"Shop","Gear upgraded!" if changed else "Need 25 coins and gear below level 10.")

@bot.tree.command(description="View your equipment")
@discord.app_commands.guild_only()
async def inventory(i: discord.Interaction):
    _,c,g,_=player(i.guild_id,i.user.id)
    await reply(i,"Inventory",f"Coins: {c} | Gear level: {g}/10")

@bot.tree.command(description="View the autonomous competitor")
@discord.app_commands.guild_only()
async def competitor(i: discord.Interaction):
    xp,c,g,_=player(i.guild_id,0)
    await reply(i,"Autonomous competitor",f"Level {1+xp//100} | XP: {xp} | Coins: {c} | Gear: {g}")

@bot.tree.command(description="View the server leaderboard")
@discord.app_commands.guild_only()
async def leaderboard(i: discord.Interaction):
    rows=db.execute("SELECT player,xp FROM players WHERE guild=? ORDER BY xp DESC,player LIMIT 10",(i.guild_id,)).fetchall()
    await reply(i,"Leaderboard","\n".join(f"{n}. "+("Autonomous bot" if p==0 else f"<@{p}>")+f" — {xp} XP" for n,(p,xp) in enumerate(rows,1)) or "No players yet.")

@tasks.loop(minutes=15)
async def npc_turn():
    for guild in bot.guilds:
        if not db.execute("SELECT 1 FROM players WHERE guild=? AND player!=0 LIMIT 1",(guild.id,)).fetchone():
            continue
        action(guild.id,0,random.randint(5,15),random.randint(1,5))
        with db:
            db.execute("UPDATE players SET coins=coins-25,gear=gear+1 WHERE guild=? AND player=0 AND coins>=25 AND gear<10",(guild.id,))

@npc_turn.before_loop
async def wait_ready():
    await bot.wait_until_ready()

if __name__ == "__main__":
    bot.run(os.environ["DISCORD_TOKEN"])
