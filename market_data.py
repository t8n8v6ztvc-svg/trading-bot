"""
market_data.py
Fetches OHLCV, indicators, and quote data using yfinance (primary)
with Alpha Vantage as optional supplemental source.
"""

import yfinance as yf
import pandas as pd
import numpy as np
import requests
from datetime import datetime


class MarketData:
    def __init__(self, av_key: str = "demo"):
        self.av_key = av_key
        self.av_base = "https://www.alphavantage.co/query"

    # ── Main entry point ──────────────────────────────────────────────────────
    def get_full_data(self, ticker: str) -> dict:
        """
        Returns a dict with:
          - ohlcv:   DataFrame (daily, 6 months)
          - intraday: DataFrame (5-min, 5 days)
          - quote:   dict of price/volume/change
          - info:    dict of fundamentals
        """
        tk = yf.Ticker(ticker)

        # Daily OHLCV — 6 months for indicator depth
        daily = tk.history(period="6mo", interval="1d", auto_adjust=True)
        if daily.empty:
            raise ValueError(f"No daily data for {ticker}")

        # Intraday 5-min — last 5 trading days
        intraday = tk.history(period="5d", interval="5m", auto_adjust=True)

        # Quote / fundamentals
        try:
            info = tk.fast_info
            quote = {
                "price":        round(float(info.last_price), 2),
                "prev_close":   round(float(info.previous_close), 2),
                "open":         round(float(info.open), 2),
                "volume":       int(info.last_volume),
                "avg_volume":   int(info.three_month_average_volume or 0),
                "week_52_high": round(float(info.fifty_two_week_high), 2),
                "week_52_low":  round(float(info.fifty_two_week_low), 2),
                "market_cap":   int(info.market_cap or 0),
            }
            price  = quote["price"]
            prev   = quote["prev_close"]
            change = round(((price - prev) / prev) * 100, 2) if prev else 0
            quote["change_pct"] = change
        except Exception:
            last = float(daily["Close"].iloc[-1])
            prev = float(daily["Close"].iloc[-2]) if len(daily) > 1 else last
            quote = {
                "price":        round(last, 2),
                "prev_close":   round(prev, 2),
                "open":         round(float(daily["Open"].iloc[-1]), 2),
                "volume":       int(daily["Volume"].iloc[-1]),
                "avg_volume":   int(daily["Volume"].mean()),
                "week_52_high": round(float(daily["High"].max()), 2),
                "week_52_low":  round(float(daily["Low"].min()), 2),
                "market_cap":   0,
                "change_pct":   round(((last - prev) / prev) * 100, 2),
            }

        # Try to get sector/PE from yf info (slower but richer)
        fund_info = {}
        try:
            slow = tk.info
            fund_info = {
                "sector":      slow.get("sector", "N/A"),
                "pe_ratio":    slow.get("trailingPE", "N/A"),
                "beta":        slow.get("beta", "N/A"),
                "short_float": slow.get("shortPercentOfFloat", "N/A"),
            }
        except Exception:
            pass

        return {
            "ohlcv":     daily,
            "intraday":  intraday,
            "quote":     quote,
            "info":      fund_info,
        }
