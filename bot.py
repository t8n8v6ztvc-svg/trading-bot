import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import pytz
from datetime import datetime, time
import os
from dotenv import load_dotenv

from market_data import MarketData
from signals import SignalEngine
from formatter import format_signal, format_watchlist, format_analysis

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
DISCORD_TOKEN   = os.getenv("DISCORD_TOKEN")
ALERT_CHANNEL   = int(os.getenv("ALERT_CHANNEL_ID", "0"))
ALPHA_VANTAGE   = os.getenv("ALPHA_VANTAGE_KEY", "demo")
ET              = pytz.timezone("America/New_York")   # Orlando = ET

MARKET_OPEN  = time(9, 30)
MARKET_CLOSE = time(16, 0)

WATCHLIST = [
    "SPY","QQQ","IWM","NVDA","MSFT","AAPL","AMZN",
    "META","GOOGL","TSLA","AMD","PLTR","AVGO","JPM",
    "GS","NFLX","COST","SMCI","COIN","MSTR",
]

# ── Bot setup ─────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
bot     = commands.Bot(command_prefix="!", intents=intents)
tree    = bot.tree

market  = MarketData(ALPHA_VANTAGE)
engine  = SignalEngine()

# ── Helpers ───────────────────────────────────────────────────────────────────
def market_is_open() -> bool:
    now = datetime.now(ET).time()
    today = datetime.now(ET).weekday()          # 0=Mon … 4=Fri
    return today < 5 and MARKET_OPEN <= now < MARKET_CLOSE

# ── Events ────────────────────────────────────────────────────────────────────
@bot.event
async def on_ready():
    await tree.sync()
    if not auto_scan.is_running():
        auto_scan.start()
    print(f"✅  Logged in as {bot.user}  |  slash commands synced")

# ── Slash commands ────────────────────────────────────────────────────────────

@tree.command(name="ping", description="Check if the bot is alive")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    now_et  = datetime.now(ET).strftime("%I:%M:%S %p ET")
    status  = "🟢 Market OPEN" if market_is_open() else "🔴 Market CLOSED"
    embed   = discord.Embed(title="🏓 Pong!", color=0x00ff88)
    embed.add_field(name="Latency",  value=f"{latency} ms",  inline=True)
    embed.add_field(name="Time",     value=now_et,            inline=True)
    embed.add_field(name="Market",   value=status,            inline=True)
    await interaction.response.send_message(embed=embed)


@tree.command(name="watchlist", description="Show the current trading watchlist")
async def watchlist_cmd(interaction: discord.Interaction):
    embed = format_watchlist(WATCHLIST)
    await interaction.response.send_message(embed=embed)


@tree.command(name="analyze", description="Deep-analyze a specific ticker")
@app_commands.describe(ticker="Stock symbol, e.g. NVDA")
async def analyze(interaction: discord.Interaction, ticker: str):
    ticker = ticker.upper()
    await interaction.response.defer(thinking=True)
    try:
        data   = await asyncio.to_thread(market.get_full_data, ticker)
        signal = engine.analyze(ticker, data)
        embed  = format_analysis(ticker, signal, data)
        await interaction.followup.send(embed=embed)
    except Exception as e:
        await interaction.followup.send(f"❌ Error analyzing **{ticker}**: {e}")


@tree.command(name="scan", description="Scan the full watchlist for the strongest signal right now")
async def scan(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    try:
        best = await run_scan()
        if best:
            embed = format_signal(best["ticker"], best["signal"], best["data"], top=True)
            await interaction.followup.send(embed=embed)
        else:
            await interaction.followup.send("⚠️ No strong signals found right now. Markets may be closed or data unavailable.")
    except Exception as e:
        await interaction.followup.send(f"❌ Scan error: {e}")


@tree.command(name="top", description="Show the top 3 buy AND top 3 sell signals from the watchlist")
async def top_signals(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    try:
        results = await run_full_scan()
        if not results:
            await interaction.followup.send("⚠️ No data available.")
            return

        buys  = [r for r in results if r["signal"]["direction"] == "BUY"][:3]
        sells = [r for r in results if r["signal"]["direction"] == "SELL"][:3]

        embeds = []
        for r in buys + sells:
            embeds.append(format_signal(r["ticker"], r["signal"], r["data"], top=False))

        if embeds:
            # Discord allows up to 10 embeds per message
            await interaction.followup.send(embeds=embeds[:10])
        else:
            await interaction.followup.send("⚠️ No strong signals found.")
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}")


@tree.command(name="price", description="Get the current price + key stats for a ticker")
@app_commands.describe(ticker="Stock symbol, e.g. AAPL")
async def price(interaction: discord.Interaction, ticker: str):
    ticker = ticker.upper()
    await interaction.response.defer(thinking=True)
    try:
        data  = await asyncio.to_thread(market.get_full_data, ticker)
        quote = data.get("quote", {})
        price_val = quote.get("price", "N/A")
        change    = quote.get("change_pct", "N/A")
        volume    = quote.get("volume", "N/A")
        high52    = quote.get("week_52_high", "N/A")
        low52     = quote.get("week_52_low", "N/A")

        color  = 0x00ff88 if str(change).startswith("-") is False else 0xff4444
        embed  = discord.Embed(title=f"📊 {ticker} — Live Quote", color=color)
        embed.add_field(name="Price",        value=f"${price_val}",  inline=True)
        embed.add_field(name="Change",       value=f"{change}%",     inline=True)
        embed.add_field(name="Volume",       value=f"{volume:,}" if isinstance(volume, int) else str(volume), inline=True)
        embed.add_field(name="52-Wk High",   value=f"${high52}",     inline=True)
        embed.add_field(name="52-Wk Low",    value=f"${low52}",      inline=True)
        embed.set_footer(text=f"Data via yfinance • {datetime.now(ET).strftime('%I:%M %p ET')}")
        await interaction.followup.send(embed=embed)
    except Exception as e:
        await interaction.followup.send(f"❌ Error fetching price for **{ticker}**: {e}")


@tree.command(name="help", description="List all available bot commands")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="📖 Trading Bot Commands", color=0x5865F2)
    cmds = {
        "/ping":       "Check bot status & market hours",
        "/watchlist":  "Show the full trading watchlist",
        "/analyze [ticker]": "Deep technical analysis for any ticker",
        "/scan":       "Find the single strongest signal right now",
        "/top":        "Show top 3 buys + top 3 sells",
        "/price [ticker]":   "Quick price & stats lookup",
        "/help":       "Show this message",
    }
    for cmd, desc in cmds.items():
        embed.add_field(name=cmd, value=desc, inline=False)
    embed.set_footer(text="Auto-alerts fire every 15 min during market hours (9:30 AM–4:00 PM ET)")
    await interaction.response.send_message(embed=embed)


# ── Background task: auto-scan every 15 min during market hours ───────────────
@tasks.loop(minutes=15)
async def auto_scan():
    if not market_is_open():
        return
    channel = bot.get_channel(ALERT_CHANNEL)
    if channel is None:
        print("⚠️  ALERT_CHANNEL_ID not set or bot lacks access.")
        return

    try:
        best = await run_scan()
        if best and best["signal"]["score"] >= 60:
            embed = format_signal(best["ticker"], best["signal"], best["data"], top=True)
            await channel.send(content="⏰ **Auto-Scan Alert**", embed=embed)
            print(f"[auto_scan] Alert sent → {best['ticker']}")
        else:
            print(f"[auto_scan] No signal strong enough to alert.")
    except Exception as e:
        print(f"[auto_scan] Error: {e}")


@auto_scan.before_loop
async def before_scan():
    await bot.wait_until_ready()


# ── Core scan helpers ─────────────────────────────────────────────────────────
async def run_scan():
    """Return single best signal across watchlist."""
    results = await run_full_scan()
    if not results:
        return None
    return results[0]


async def run_full_scan():
    """Return all signals sorted by score desc."""
    results = []
    for ticker in WATCHLIST:
        try:
            data   = await asyncio.to_thread(market.get_full_data, ticker)
            signal = engine.analyze(ticker, data)
            if signal["direction"] in ("BUY", "SELL"):
                results.append({"ticker": ticker, "signal": signal, "data": data})
        except Exception as e:
            print(f"[scan] {ticker} skipped: {e}")

    results.sort(key=lambda x: x["signal"]["score"], reverse=True)
    return results


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
