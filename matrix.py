"""Venca Trend Matrix - daily trend scores for FX and commodities.
Writes data/matrix.json and data/matrix.csv. Runs on GitHub Actions."""
import json, math, os, datetime as dt
import pandas as pd
import yfinance as yf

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

def main():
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
            rows.append({"instrument": name, "ticker": tk, **res})
    rows.sort(key=lambda r: abs(r["matrix"]), reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    out = {"updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
           "method": "Matrix = weighted momentum t-stats (20/60/120d). LT = price vs 200d and 50d vs 200d. ST = price vs 20d and 20d momentum. Confidence = signals agreeing (0-5).",
           "instruments": rows}
    os.makedirs("data", exist_ok=True)
    with open("data/matrix.json", "w") as f:
        json.dump(out, f, indent=2)
    pd.DataFrame(rows).to_csv("data/matrix.csv", index=False)
    print(pd.DataFrame(rows)[["rank", "instrument", "price", "today_pct", "matrix", "lt", "st", "confidence"]].to_string(index=False))

if __name__ == "__main__":
    main()
