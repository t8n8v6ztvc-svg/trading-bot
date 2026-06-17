"""
formatter.py
Builds rich Discord Embed objects from signal data.
"""

import discord
from datetime import datetime
import pytz

ET = pytz.timezone("America/New_York")


def _color(direction: str, score: int) -> int:
    if direction == "BUY":
        return 0x00ff88      # green
    elif direction == "SELL":
        return 0xff4444      # red
    return 0xaaaaaa          # grey for neutral


def _direction_emoji(direction: str) -> str:
    return {"BUY": "🟢 BUY", "SELL": "🔴 SELL", "NEUTRAL": "⚪ NEUTRAL"}.get(direction, direction)


def format_signal(ticker: str, signal: dict, data: dict, top: bool = False) -> discord.Embed:
    direction  = signal["direction"]
    score      = signal["score"]
    quote      = data.get("quote", {})
    price      = quote.get("price", "N/A")
    change_pct = quote.get("change_pct", "N/A")
    volume     = quote.get("volume", 0)

    change_arrow = "▲" if str(change_pct).replace("-","")[0] != "-" and float(change_pct) >= 0 else "▼"
    change_color = "+" if float(change_pct) >= 0 else ""

    title = f"{'🏆 TOP PICK — ' if top else ''}{ticker}  {_direction_emoji(direction)}"
    embed = discord.Embed(title=title, color=_color(direction, score))

    # Header row
    embed.add_field(
        name="💵 Price",
        value=f"**${price}**\n{change_arrow} {change_color}{change_pct}%",
        inline=True
    )
    embed.add_field(
        name="📊 Signal Score",
        value=f"**{score}/100**\n{signal['conviction']}",
        inline=True
    )
    embed.add_field(
        name="📈 Volume",
        value=f"{volume:,}\n{signal.get('vol_ratio','?')}x avg",
        inline=True
    )

    # Trade levels
    if direction != "NEUTRAL":
        embed.add_field(
            name="🎯 Entry",
            value=f"**${signal['entry']}**",
            inline=True
        )
        embed.add_field(
            name="🛑 Stop Loss",
            value=f"**${signal['stop']}**",
            inline=True
        )
        embed.add_field(
            name="⚖️ Risk/Reward",
            value=f"**1:{signal['risk_reward']}**",
            inline=True
        )
        embed.add_field(
            name="🎯 Targets",
            value=(
                f"**T1:** ${signal['target1']}\n"
                f"**T2:** ${signal['target2']}\n"
                f"**T3:** ${signal['target3']}"
            ),
            inline=True
        )

    # Indicators summary
    indicators = (
        f"**RSI:** {signal.get('rsi', 'N/A')}\n"
        f"**ADX:** {signal.get('adx', 'N/A')}\n"
        f"**Stoch %K:** {signal.get('stoch_k', 'N/A')}"
    )
    embed.add_field(name="🔬 Indicators", value=indicators, inline=True)

    emas = (
        f"**EMA9:** ${signal.get('ema9','N/A')}\n"
        f"**EMA21:** ${signal.get('ema21','N/A')}\n"
        f"**EMA50:** ${signal.get('ema50','N/A')}"
    )
    embed.add_field(name="📉 EMAs", value=emas, inline=True)

    # Pivot points
    pivots = signal.get("pivots", {})
    if pivots:
        pv_text = (
            f"**R2:** ${pivots.get('R2', 'N/A'):.2f}\n"
            f"**R1:** ${pivots.get('R1', 'N/A'):.2f}\n"
            f"**P:**  ${pivots.get('P',  'N/A'):.2f}\n"
            f"**S1:** ${pivots.get('S1', 'N/A'):.2f}\n"
            f"**S2:** ${pivots.get('S2', 'N/A'):.2f}"
        )
        embed.add_field(name="📌 Pivot Points", value=pv_text, inline=True)

    # ATR / position
    embed.add_field(
        name="📐 ATR (14)",
        value=f"${signal.get('atr','N/A')}",
        inline=True
    )
    embed.add_field(
        name="📍 52-Wk Position",
        value=f"{signal.get('pos_52wk','N/A')}%",
        inline=True
    )
    embed.add_field(
        name="🌊 CMF",
        value=str(signal.get("cmf", "N/A")),
        inline=True
    )

    # Key reasons
    reasons = signal.get("reasons", [])
    if reasons:
        embed.add_field(
            name="📝 Key Reasons",
            value="\n".join(f"• {r}" for r in reasons),
            inline=False
        )

    embed.set_footer(text=f"Signal generated {datetime.now(ET).strftime('%I:%M %p ET')} • Not financial advice")
    return embed


def format_analysis(ticker: str, signal: dict, data: dict) -> discord.Embed:
    """Deep analysis embed — same as signal but with extra fundamentals block."""
    embed = format_signal(ticker, signal, data, top=False)
    embed.title = f"🔭 Deep Analysis — {ticker}"

    info = data.get("info", {})
    if info:
        fund_text = (
            f"**Sector:** {info.get('sector', 'N/A')}\n"
            f"**P/E Ratio:** {info.get('pe_ratio', 'N/A')}\n"
            f"**Beta:** {info.get('beta', 'N/A')}\n"
            f"**Short Float:** {info.get('short_float', 'N/A')}"
        )
        embed.add_field(name="🏦 Fundamentals", value=fund_text, inline=False)

    quote = data.get("quote", {})
    mktcap = quote.get("market_cap", 0)
    if mktcap:
        if mktcap >= 1e12:
            cap_str = f"${mktcap/1e12:.2f}T"
        elif mktcap >= 1e9:
            cap_str = f"${mktcap/1e9:.2f}B"
        else:
            cap_str = f"${mktcap/1e6:.2f}M"
        embed.add_field(name="💰 Market Cap", value=cap_str, inline=True)

    embed.add_field(
        name="📅 52-Week Range",
        value=f"${quote.get('week_52_low','N/A')} — ${quote.get('week_52_high','N/A')}",
        inline=True
    )

    # Bar chart of score
    filled   = int(signal["score"] / 10)
    unfilled = 10 - filled
    bar = "█" * filled + "░" * unfilled
    embed.add_field(
        name="Signal Strength",
        value=f"`{bar}` {signal['score']}/100",
        inline=False
    )

    return embed


def format_watchlist(watchlist: list) -> discord.Embed:
    embed = discord.Embed(
        title="📋 Trading Watchlist",
        description="Your monitored tickers — scanned every 15 min during market hours",
        color=0x5865F2
    )
    chunks = [watchlist[i:i+5] for i in range(0, len(watchlist), 5)]
    for i, chunk in enumerate(chunks):
        embed.add_field(
            name=f"Group {i+1}",
            value=" | ".join(f"`{t}`" for t in chunk),
            inline=False
        )
    embed.add_field(name="Total", value=str(len(watchlist)), inline=True)
    embed.add_field(name="Market Hours (ET)", value="9:30 AM – 4:00 PM", inline=True)
    embed.add_field(name="Scan Interval", value="Every 15 minutes", inline=True)
    embed.set_footer(text="Use /analyze [ticker] for deep analysis on any symbol")
    return embed
