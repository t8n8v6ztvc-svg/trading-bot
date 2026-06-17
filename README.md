# 📈 Trading Signal Bot — Setup Guide

A Discord bot that scans your watchlist every 15 minutes during market hours, scores each ticker using 10+ technical indicators, and fires buy/sell alerts with entry, stop-loss, and multi-target levels.

---

## ⚡ Quick Start (5 steps)

### Step 1 — Install Python
Make sure you have **Python 3.10+** installed.
```
python --version
```

### Step 2 — Install dependencies
```bash
pip install -r requirements.txt
```

### Step 3 — Create your Discord bot

1. Go to **https://discord.com/developers/applications**
2. Click **New Application** → give it a name (e.g. "Trading Bot")
3. Go to **Bot** tab → click **Add Bot**
4. Under **Token**, click **Reset Token** → copy it
5. Under **Privileged Gateway Intents**, enable:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
6. Go to **OAuth2 → URL Generator**:
   - Scopes: ✅ `bot` + ✅ `applications.commands`
   - Bot Permissions: ✅ `Send Messages` + ✅ `Embed Links` + ✅ `Read Message History`
7. Copy the generated URL → paste in browser → invite bot to your server

### Step 4 — Configure environment

```bash
cp .env.example .env
```

Edit `.env`:
```
DISCORD_TOKEN=paste_your_bot_token_here
ALERT_CHANNEL_ID=paste_your_channel_id_here
ALPHA_VANTAGE_KEY=demo
```

**Getting the Channel ID:**
1. In Discord → Settings → Advanced → Enable **Developer Mode**
2. Right-click your alert channel → **Copy Channel ID**
3. Paste into `.env`

**Alpha Vantage (optional):**
- Free key at: https://www.alphavantage.co/support/#api-key
- Leave as `demo` if you only want yfinance data (works fine)

### Step 5 — Run the bot
```bash
python bot.py
```

You should see: `✅ Logged in as [BotName] | slash commands synced`

---

## 🤖 Slash Commands

| Command | Description |
|---------|-------------|
| `/ping` | Bot status, latency, market open/closed |
| `/watchlist` | View all 20 tickers being monitored |
| `/scan` | Find the single strongest buy/sell signal right now |
| `/top` | Show top 3 buys + top 3 sells |
| `/analyze NVDA` | Deep analysis for any ticker |
| `/price AAPL` | Quick price + key stats |
| `/help` | List all commands |

---

## 📊 Signal Explained

Each ticker gets a **score from 0–100**:

| Score | Signal | Meaning |
|-------|--------|---------|
| 65–100 | 🟢 BUY | Bullish — momentum, trend, volume aligned |
| 35–64 | ⚪ NEUTRAL | Mixed signals — stay out |
| 0–34 | 🔴 SELL | Bearish — use as short or exit signal |

### Indicators Used (10+ total):
- **Trend:** EMA 9/21/50/200 stack, ADX
- **Momentum:** RSI(14), Stochastic(14,3), MACD(12,26,9), Rate of Change
- **Volume:** OBV, Volume spike, Chaikin Money Flow (CMF)
- **Volatility:** ATR(14), Bollinger Bands(20,2)
- **Levels:** Classic Pivot Points (P, R1/R2/R3, S1/S2/S3), VWAP (intraday)

### Trade Levels (ATR-based):
- **Entry** — current price at signal
- **Stop Loss** — 1.5× ATR away (risk control)
- **Target 1** — 1.5× ATR (conservative)
- **Target 2** — 2.5× ATR (main target)
- **Target 3** — 4.0× ATR (runner target)
- **Risk/Reward** — calculated automatically

---

## ⏰ Auto-Alerts

The bot fires an alert every **15 minutes** from **9:30 AM – 4:00 PM ET** (Orlando time).
It only posts when a signal scores **≥ 60/100** to reduce noise.

---

## ⚠️ Disclaimer

This bot is for **educational and informational purposes only**.
It is **not financial advice**. Always do your own research.
Past performance of technical signals does not guarantee future results.

---

## 🛠 Troubleshooting

| Problem | Fix |
|---------|-----|
| `No module named 'discord'` | Run `pip install -r requirements.txt` |
| Bot is online but no slash commands | Wait 1–2 min after first start; commands can take time to sync globally |
| `ALERT_CHANNEL_ID not set` | Make sure `.env` has the correct channel ID with no quotes |
| `No data for ticker` | yfinance occasionally has rate limits; bot will skip and retry next scan |
| Slash commands not showing | Kick and re-invite the bot using the OAuth URL from Step 3 |
