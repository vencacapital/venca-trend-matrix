"""Venca Trend Matrix - daily trend scores for FX and commodities.
Writes data/matrix.json and data/matrix.csv. Runs on GitHub Actions."""
import json, math, os, datetime as dt
import pandas as pd
import yfinance as yf
from yields import all_yields

INSTRUMENTS = {
    "AUD/USD": "AUDUSD=X", "NZD/USD": "NZDUSD=X", "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X", "USD/JPY": "JPY=X", "USD/CAD": "CAD=X",
    "USD/CHF": "CHF=X", "AUD/NZD": "AUDNZD=X", "AUD/JPY": "AUDJPY=X",
    "NZD/JPY": "NZDJPY=X", "EUR/JPY": "EURJPY=X", "GBP/JPY": "GBPJPY=X",
    "EUR/GBP": "EURGBP=X", "EUR/AUD": "EURAUD=X", "GBP/AUD": "GBPAUD=X",
    "Gold": "GC=F", "Silver": "SI=F", "WTI Crude": "CL=F",
    "Brent Crude": "BZ=F", "Copper": "HG=F", "Natural Gas": "NG=F",
}

def score_one(close: pd.Series):
    close = close.dropna()
    if len(close) < 210:
        return None
    last = float(close.iloc[-1])
    rets = close.pct_change().dropna()
    # Momentum t-stats over 20/60/120 days (return divided by expected noise)
    ts = []
    for n in (20, 60, 120):
        r = math.log(close.iloc[-1] / close.iloc[-1 - n])
        vol = rets.iloc[-n:].std() * math.sqrt(n)
        ts.append(r / vol if vol > 0 else 0.0)
    matrix = round(100 * (0.25 * ts[0] + 0.35 * ts[1] + 0.40 * ts[2]))
    sma20, sma50, sma200 = (close.rolling(n).mean().iloc[-1] for n in (20, 50, 200))
    lt = 1 if (last > sma200 and sma50 > sma200) else -1 if (last < sma200 and sma50 < sma200) else 0
    st = 1 if (last > sma20 and ts[0] > 0) else -1 if (last < sma20 and ts[0] < 0) else 0
    direction = 1 if matrix > 0 else -1
    # Confidence: signals agreeing with the matrix direction (0-5); momentum only counts when |t| > 1
    signals = [lt, st, *(1 if t > 1.0 else -1 if t < -1.0 else 0 for t in ts)]
    confidence = sum(1 for s in signals if s == direction)
    today = float(close.iloc[-1] / close.iloc[-2] - 1) * 100
    return {"price": last, "today_pct": round(today, 2), "matrix": matrix,
            "lt": lt, "st": st, "confidence": confidence}

def spread_info(name, close, ylds):
    """2y spread (base minus quote), its 20-day change, and 60-day correlation of spread changes vs price changes."""
    if "/" not in name: return {}
    base, quote = name.split("/")
    if base not in ylds or quote not in ylds: return {"spread": None}
    sp = (ylds[base] - ylds[quote]).dropna()
    if len(sp) < 80: print("spread short", name, len(sp), len(ylds[base]), len(ylds[quote]), ylds[quote].index[:2].tolist())
    if len(sp) < 80 or (pd.Timestamp.now() - sp.index[-1]).days > 14: return {"spread": None}
    px = close.dropna(); px.index = px.index.tz_localize(None) if px.index.tz is not None else px.index
    j = pd.concat([sp.rename("s"), px.rename("p")], axis=1).dropna()
    corr = j["s"].diff(5).iloc[-60:].corr(j["p"].pct_change(5).iloc[-60:]) if len(j) > 70 else None
    chg = float(sp.iloc[-1] - sp.iloc[-21]) if len(sp) > 21 else None
    return {"spread": round(float(sp.iloc[-1]), 3), "spread_chg_20d": None if chg is None else round(chg, 3),
            "spread_corr_60d": None if corr is None or pd.isna(corr) else round(float(corr), 2)}

def main():
    ylds, ystatus = all_yields()
    print("Yields:", ystatus)
    tickers = list(INSTRUMENTS.values())
    data = yf.download(tickers, period="2y", interval="1d", auto_adjust=False,
                       progress=False, group_by="ticker", threads=True)
    rows = []
    for name, tk in INSTRUMENTS.items():
        try:
            res = score_one(data[tk]["Close"])
        except Exception as e:
            print(f"skip {name}: {e}")
            res = None
        if res:
            si = spread_info(name, data[tk]["Close"], ylds)
            if si.get("spread") is not None and si.get("spread_chg_20d") is not None:
                # Rates agree when the 20-day spread change points the same way as the trend
                agree = (si["spread_chg_20d"] > 0) == (res["matrix"] > 0)
                si["rates_agree"] = agree
                if not agree:
                    res["confidence"] = max(0, res["confidence"] - 1)
            rows.append({"instrument": name, "ticker": tk, **res, **si})
    rows.sort(key=lambda r: abs(r["matrix"]), reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    out = {"updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
           "method": "Spread = base minus quote 2y govt yield; rates_agree = 20d spread change points with the trend (confidence -1 if not). Matrix = weighted momentum t-stats (20/60/120d). LT = price vs 200d and 50d vs 200d. ST = price vs 20d and 20d momentum. Confidence = signals agreeing (0-5).",
           "yield_sources": ystatus, "instruments": rows}
    os.makedirs("data", exist_ok=True)
    with open("data/matrix.json", "w") as f:
        json.dump(out, f, indent=2)
    pd.DataFrame(rows).to_csv("data/matrix.csv", index=False)
    print(pd.DataFrame(rows)[["rank", "instrument", "price", "today_pct", "matrix", "lt", "st", "confidence"]].to_string(index=False))

if __name__ == "__main__":
    main()
