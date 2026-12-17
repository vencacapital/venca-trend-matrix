import io, requests, pandas as pd
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept":"*/*"}
raw=requests.get("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv",headers=H,timeout=60).content.decode("latin-1")
print("AU HEAD:"); [print(" ",l[:300]) for l in raw.splitlines()[:12]]; print(" LAST:",raw.splitlines()[-1][:200])
for u in ["https://www.rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily.xlsx","https://www.rbnz.govt.nz/statistics/series/exchange-and-interest-rates/wholesale-interest-rates"]:
    try: r=requests.get(u,headers=H,timeout=60); print("NZ",r.status_code,len(r.content),u)
    except Exception as e: print("NZ ERR",e)
try:
    r=requests.get("https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&lastNObservations=5",headers=H,timeout=120); print("EA",r.status_code,r.text[-300:])
except Exception as e: print("EA ERR",e)
for cube in ["rendoblid","rendeidglfzch"]:
    try:
        t=requests.get(f"https://data.snb.ch/api/cube/{cube}/data/csv/en",headers=H,timeout=60).text; L=t.splitlines(); print("CH",cube,L[:4],L[-3:])
    except Exception as e: print("CH ERR",cube,e)
