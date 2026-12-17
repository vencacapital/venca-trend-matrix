"""Free daily 2-year government bond yields from official sources.
Each fetcher returns a pandas Series (date index, % yield). Failures return None."""
import io, zipfile
import pandas as pd
import requests

H = {"User-Agent": "Mozilla/5.0 (venca-trend-matrix; contact dave@vencacapital.com)"}
def get(url, **kw):
    r = requests.get(url, headers=H, timeout=60, **kw); r.raise_for_status(); return r

def us():
    df = pd.read_csv(io.StringIO(get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2").text))
    df.columns = ["date", "y"]; df["y"] = pd.to_numeric(df["y"], errors="coerce")
    return df.dropna().set_index(pd.to_datetime(df.dropna()["date"]))["y"]

def au():
    raw = get("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv").content.decode("latin-1")
    df = pd.read_csv(io.StringIO(raw), header=None, skiprows=1)
    title = df.iloc[0].astype(str)
    col = [i for i, t in enumerate(title) if "2 years" in t.lower() and "commonwealth" in t.lower()][0]
    data = df[df[0].astype(str).str.match(r"\d{2}-[A-Za-z]{3}-\d{4}")]
    s = pd.Series(pd.to_numeric(data[col], errors="coerce").values, index=pd.to_datetime(data[0], format="%d-%b-%Y"))
    return s.dropna()

def nz():
    b = get("https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily.xlsx").content
    df = pd.read_excel(io.BytesIO(b), header=None)
    hdr_row = df.index[df.astype(str).apply(lambda r: r.str.contains("2 year", case=False).any(), axis=1)][0]
    col = [i for i, v in enumerate(df.iloc[hdr_row].astype(str)) if "2 year" in v.lower() and "government" in " ".join(df.iloc[max(0,hdr_row-2):hdr_row+1, i].astype(str)).lower()]
    col = col[0] if col else [i for i, v in enumerate(df.iloc[hdr_row].astype(str)) if "2 year" in v.lower()][0]
    d = pd.to_datetime(df[0], errors="coerce"); v = pd.to_numeric(df[col], errors="coerce")
    return pd.Series(v.values, index=d).dropna()

def ea():
    # German 2y government yield (Bundesbank) as the euro benchmark; ECB curve as fallback
    try:
        url = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A?format=csv&lang=en&startPeriod=2024-01-01"
        raw = get(url).text.splitlines()
        rows = [l.split(",") for l in raw if l[:2] in ("20",)]
        s = pd.Series({pd.Timestamp(r[0]): pd.to_numeric(r[1], errors="coerce") for r in rows}).dropna()
        if len(s) > 50: return s
    except Exception:
        pass
    url = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&startPeriod=2024-01-01"
    r = requests.get(url, headers=H, timeout=180); r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    return pd.Series(df["OBS_VALUE"].values, index=pd.to_datetime(df["TIME_PERIOD"])).dropna()

def ca():
    j = get("https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/json?start_date=2024-01-01").json()
    return pd.Series({pd.Timestamp(o["d"]): float(o["BD.CDN.2YR.DQ.YLD"]["v"]) for o in j["observations"] if o.get("BD.CDN.2YR.DQ.YLD", {}).get("v")})

def jp():
    raw = get("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv").content.decode("latin-1")
    df = pd.read_csv(io.StringIO(raw), skiprows=1)
    d = pd.to_datetime(df.iloc[:, 0], errors="coerce"); v = pd.to_numeric(df["2Y"], errors="coerce")
    s = pd.Series(v.values, index=d).dropna(); return s[s.index > "2024-01-01"]

def uk():
    url = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
           "&Datefrom=01/Jan/2024&Dateto=now&SeriesCodes=IUDSNZC&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    df = pd.read_csv(io.StringIO(get(url).text))
    return pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values, index=pd.to_datetime(df.iloc[:, 0], format="%d %b %Y")).dropna()

def ch():
    raw = get("https://data.snb.ch/api/cube/rendoblid/data/csv/en").text
    df = pd.read_csv(io.StringIO(raw), sep=";", skiprows=2)
    df = df[df["D0"].astype(str).str.upper() == "2J"]
    return pd.Series(pd.to_numeric(df["Value"], errors="coerce").values, index=pd.to_datetime(df["Date"])).dropna()

SOURCES = {"USD": us, "AUD": au, "NZD": nz, "EUR": ea, "CAD": ca, "JPY": jp, "GBP": uk, "CHF": ch}

def all_yields():
    out, status = {}, {}
    for ccy, fn in SOURCES.items():
        try:
            s = fn().sort_index(); s = s[~s.index.duplicated()]
            out[ccy] = s; status[ccy] = f"ok, last {s.index[-1].date()} = {s.iloc[-1]:.3f}%"
        except Exception as e:
            status[ccy] = f"FAILED: {type(e).__name__}: {str(e)[:120]}"
    return out, status

if __name__ == "__main__":
    _, st = all_yields()
    for k, v in st.items(): print(k, v)
