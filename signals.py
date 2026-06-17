"""
signals.py
Technical signal engine.

Indicators used:
  Trend   : EMA 9/21/50/200, VWAP (intraday), ADX
  Momentum: RSI(14), Stochastic(14,3), MACD(12,26,9), Rate-of-Change
  Volume  : OBV, Volume spike vs 20-day avg, CMF(20)
  Volatility: ATR(14), Bollinger Bands(20,2)
  Support/Resistance: Pivot Points, recent swing highs/lows

Scoring: Each indicator votes +/- with a weight.
  Score 0-100. ≥ 65 = BUY, ≤ 35 = SELL, else NEUTRAL.
"""

import pandas as pd
import numpy as np


class SignalEngine:

    # ── Indicator helpers ─────────────────────────────────────────────────────

    @staticmethod
    def ema(series: pd.Series, period: int) -> pd.Series:
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def sma(series: pd.Series, period: int) -> pd.Series:
        return series.rolling(period).mean()

    def rsi(self, close: pd.Series, period: int = 14) -> pd.Series:
        delta = close.diff()
        gain  = delta.clip(lower=0).rolling(period).mean()
        loss  = (-delta.clip(upper=0)).rolling(period).mean()
        rs    = gain / loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def macd(self, close: pd.Series):
        fast = self.ema(close, 12)
        slow = self.ema(close, 26)
        line = fast - slow
        sig  = self.ema(line, 9)
        hist = line - sig
        return line, sig, hist

    def bollinger(self, close: pd.Series, period: int = 20, std: float = 2.0):
        mid   = self.sma(close, period)
        sigma = close.rolling(period).std()
        upper = mid + std * sigma
        lower = mid - std * sigma
        return upper, mid, lower

    def atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        hl  = df["High"] - df["Low"]
        hpc = (df["High"] - df["Close"].shift()).abs()
        lpc = (df["Low"]  - df["Close"].shift()).abs()
        tr  = pd.concat([hl, hpc, lpc], axis=1).max(axis=1)
        return tr.rolling(period).mean()

    def stochastic(self, df: pd.DataFrame, k: int = 14, d: int = 3):
        low_k  = df["Low"].rolling(k).min()
        high_k = df["High"].rolling(k).max()
        k_val  = 100 * (df["Close"] - low_k) / (high_k - low_k).replace(0, np.nan)
        d_val  = k_val.rolling(d).mean()
        return k_val, d_val

    def obv(self, df: pd.DataFrame) -> pd.Series:
        direction = np.sign(df["Close"].diff())
        return (direction * df["Volume"]).fillna(0).cumsum()

    def adx(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        up   = df["High"].diff()
        down = -df["Low"].diff()
        pdm  = up.where((up > down) & (up > 0), 0)
        ndm  = down.where((down > up) & (down > 0), 0)
        atr_ = self.atr(df, period)
        pdi  = 100 * self.ema(pdm, period) / atr_.replace(0, np.nan)
        ndi  = 100 * self.ema(ndm, period) / atr_.replace(0, np.nan)
        dx   = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
        return self.ema(dx, period), pdi, ndi

    def cmf(self, df: pd.DataFrame, period: int = 20) -> pd.Series:
        mfv = ((df["Close"] - df["Low"]) - (df["High"] - df["Close"])) / \
              (df["High"] - df["Low"]).replace(0, np.nan) * df["Volume"]
        return mfv.rolling(period).sum() / df["Volume"].rolling(period).sum()

    def vwap(self, df: pd.DataFrame) -> float:
        """Intraday VWAP from today's bars only."""
        if df.empty:
            return np.nan
        typical = (df["High"] + df["Low"] + df["Close"]) / 3
        return float((typical * df["Volume"]).sum() / df["Volume"].replace(0, np.nan).sum())

    def pivot_points(self, df: pd.DataFrame):
        """Classic daily pivot points from yesterday's candle."""
        if len(df) < 2:
            return {}
        prev = df.iloc[-2]
        H, L, C = float(prev["High"]), float(prev["Low"]), float(prev["Close"])
        P  = (H + L + C) / 3
        R1 = 2 * P - L
        S1 = 2 * P - H
        R2 = P + (H - L)
        S2 = P - (H - L)
        R3 = H + 2 * (P - L)
        S3 = L - 2 * (H - P)
        return {"P": P, "R1": R1, "R2": R2, "R3": R3,
                "S1": S1, "S2": S2, "S3": S3}

    # ── Main analyze ──────────────────────────────────────────────────────────

    def analyze(self, ticker: str, data: dict) -> dict:
        df  = data["ohlcv"].copy()
        intra = data.get("intraday", pd.DataFrame())

        if len(df) < 50:
            return {"direction": "NEUTRAL", "score": 50, "reason": "Insufficient data"}

        close  = df["Close"]
        volume = df["Volume"]
        price  = float(close.iloc[-1])

        votes = []   # list of (weight, bullish_bool)

        # ── 1. EMA Trend Stack ─────────────────────────────────────────────
        e9   = float(self.ema(close, 9).iloc[-1])
        e21  = float(self.ema(close, 21).iloc[-1])
        e50  = float(self.ema(close, 50).iloc[-1])
        e200 = float(self.ema(close, 200).iloc[-1])

        votes.append((10, price > e9))
        votes.append((10, price > e21))
        votes.append((8,  price > e50))
        votes.append((8,  price > e200))
        votes.append((5,  e9 > e21))       # golden cross short
        votes.append((5,  e50 > e200))     # golden cross long

        # ── 2. RSI ─────────────────────────────────────────────────────────
        rsi_val = float(self.rsi(close).iloc[-1])
        rsi_prev = float(self.rsi(close).iloc[-2])
        if rsi_val < 30:
            votes.append((12, True))       # oversold → bullish
        elif rsi_val > 70:
            votes.append((12, False))      # overbought → bearish
        else:
            votes.append((6, rsi_val > 50))

        # RSI momentum (direction of RSI)
        votes.append((4, rsi_val > rsi_prev))

        # ── 3. MACD ────────────────────────────────────────────────────────
        macd_line, macd_sig, macd_hist = self.macd(close)
        ml  = float(macd_line.iloc[-1])
        ms  = float(macd_sig.iloc[-1])
        mh  = float(macd_hist.iloc[-1])
        mhp = float(macd_hist.iloc[-2])

        votes.append((8, ml > ms))               # MACD above signal
        votes.append((6, ml > 0))                # MACD above zero
        votes.append((5, mh > 0))                # positive histogram
        votes.append((4, mh > mhp))              # histogram expanding bullish

        # ── 4. Stochastic ──────────────────────────────────────────────────
        k, d = self.stochastic(df)
        k_val = float(k.iloc[-1])
        d_val = float(d.iloc[-1])
        if k_val < 20:
            votes.append((8, True))
        elif k_val > 80:
            votes.append((8, False))
        else:
            votes.append((4, k_val > d_val))

        # ── 5. Bollinger Bands ─────────────────────────────────────────────
        bb_upper, bb_mid, bb_lower = self.bollinger(close)
        bbu = float(bb_upper.iloc[-1])
        bbl = float(bb_lower.iloc[-1])
        bbm = float(bb_mid.iloc[-1])
        bb_width = (bbu - bbl) / bbm if bbm else 0

        votes.append((6, price > bbm))           # above midband
        if price <= bbl:
            votes.append((7, True))              # touching lower band (mean revert)
        elif price >= bbu:
            votes.append((7, False))             # touching upper band

        # ── 6. Volume analysis ─────────────────────────────────────────────
        vol_now = float(volume.iloc[-1])
        vol_avg = float(volume.rolling(20).mean().iloc[-1])
        vol_spike = vol_now >= 1.5 * vol_avg

        obv_series = self.obv(df)
        obv_slope  = float(obv_series.iloc[-1]) - float(obv_series.iloc[-5])
        votes.append((7, obv_slope > 0))         # OBV rising

        if vol_spike:
            # Confirm direction with price action
            votes.append((5, close.iloc[-1] > close.iloc[-2]))

        cmf_val = float(self.cmf(df).iloc[-1])
        votes.append((6, cmf_val > 0))

        # ── 7. ADX (trend strength) ────────────────────────────────────────
        adx_val, pdi_val, ndi_val = self.adx(df)
        adx_now = float(adx_val.iloc[-1])
        pdi_now = float(pdi_val.iloc[-1])
        ndi_now = float(ndi_val.iloc[-1])

        if adx_now > 25:
            votes.append((8, pdi_now > ndi_now))  # trend direction
        # Below 25 = choppy, add small weight
        else:
            votes.append((3, pdi_now > ndi_now))

        # ── 8. VWAP (intraday) ─────────────────────────────────────────────
        if not intra.empty:
            vwap_val = self.vwap(intra)
            if not np.isnan(vwap_val):
                votes.append((7, price > vwap_val))

        # ── 9. Rate of Change ─────────────────────────────────────────────
        roc5  = (price - float(close.iloc[-6])) / float(close.iloc[-6]) * 100 if len(close) >= 6 else 0
        roc20 = (price - float(close.iloc[-21])) / float(close.iloc[-21]) * 100 if len(close) >= 21 else 0
        votes.append((4, roc5 > 0))
        votes.append((4, roc20 > 0))

        # ── 10. 52-Week position ───────────────────────────────────────────
        high52 = float(close.rolling(252).max().iloc[-1])
        low52  = float(close.rolling(252).min().iloc[-1])
        pos52  = (price - low52) / (high52 - low52) if high52 != low52 else 0.5
        votes.append((3, pos52 > 0.5))

        # ── Compute score ─────────────────────────────────────────────────
        total_weight = sum(w for w, _ in votes)
        bull_weight  = sum(w for w, b in votes if b)
        score        = round((bull_weight / total_weight) * 100) if total_weight else 50

        if score >= 65:
            direction = "BUY"
        elif score <= 35:
            direction = "SELL"
        else:
            direction = "NEUTRAL"

        # ── ATR for targets ───────────────────────────────────────────────
        atr_val = float(self.atr(df).iloc[-1])

        # Entry / Stop / Targets
        if direction == "BUY":
            entry  = round(price, 2)
            stop   = round(price - 1.5 * atr_val, 2)
            t1     = round(price + 1.5 * atr_val, 2)
            t2     = round(price + 2.5 * atr_val, 2)
            t3     = round(price + 4.0 * atr_val, 2)
        elif direction == "SELL":
            entry  = round(price, 2)
            stop   = round(price + 1.5 * atr_val, 2)
            t1     = round(price - 1.5 * atr_val, 2)
            t2     = round(price - 2.5 * atr_val, 2)
            t3     = round(price - 4.0 * atr_val, 2)
        else:
            entry = stop = t1 = t2 = t3 = price

        risk_reward = round(abs(t2 - entry) / abs(entry - stop), 2) if entry != stop else 0

        # ── Pivot levels ──────────────────────────────────────────────────
        pivots = self.pivot_points(df)

        # ── Conviction label ──────────────────────────────────────────────
        if score >= 80 or score <= 20:
            conviction = "🔥 VERY HIGH"
        elif score >= 70 or score <= 30:
            conviction = "⚡ HIGH"
        elif score >= 60 or score <= 40:
            conviction = "✅ MODERATE"
        else:
            conviction = "⚪ LOW"

        # ── Key reasons ───────────────────────────────────────────────────
        reasons = []
        if price > e50:  reasons.append("Price above 50 EMA")
        if price > e200: reasons.append("Price above 200 EMA")
        if rsi_val < 35: reasons.append(f"RSI oversold ({rsi_val:.1f})")
        if rsi_val > 65: reasons.append(f"RSI overbought ({rsi_val:.1f})")
        if ml > ms:      reasons.append("MACD bullish crossover")
        if ml < ms:      reasons.append("MACD bearish crossover")
        if adx_now > 25: reasons.append(f"Strong trend (ADX {adx_now:.1f})")
        if vol_spike:    reasons.append(f"Volume spike ({vol_now/vol_avg:.1f}x avg)")
        if cmf_val > 0.1: reasons.append("Strong buying pressure (CMF)")
        if cmf_val < -0.1: reasons.append("Strong selling pressure (CMF)")

        return {
            "direction":   direction,
            "score":       score,
            "conviction":  conviction,
            "entry":       entry,
            "stop":        stop,
            "target1":     t1,
            "target2":     t2,
            "target3":     t3,
            "risk_reward": risk_reward,
            "atr":         round(atr_val, 2),
            "rsi":         round(rsi_val, 1),
            "macd_hist":   round(mh, 4),
            "adx":         round(adx_now, 1),
            "stoch_k":     round(k_val, 1),
            "bb_width":    round(bb_width, 4),
            "cmf":         round(cmf_val, 3),
            "vol_ratio":   round(vol_now / vol_avg, 2) if vol_avg else 1,
            "pivots":      pivots,
            "ema9":        round(e9, 2),
            "ema21":       round(e21, 2),
            "ema50":       round(e50, 2),
            "ema200":      round(e200, 2),
            "reasons":     reasons[:5],
            "pos_52wk":    round(pos52 * 100, 1),
        }
