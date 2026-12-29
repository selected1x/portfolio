"""Current fixture/price snapshot adapter. Never requests historical paid endpoints."""
import requests
import pandas as pd
from sports_core import FIELDS
from datetime import datetime, timezone
BASE="https://api.the-odds-api.com/v4"
def fetch(path,key,**params):
    try:
        r=requests.get(BASE+path,params={"apiKey":key,**params},timeout=35)
    except requests.RequestException:
        raise RuntimeError("Ağ bağlantısı başarısız.") from None
    if not r.ok:raise RuntimeError(f"API HTTP {r.status_code}. Anahtar, kota ve kapsama alanını kontrol et.")
    return r.json(),r.headers.get("x-requests-remaining","bilinmiyor")
def leagues(key):
    data,_=fetch("/sports",key)
    return {item["key"]:item["title"] for item in data if item.get("active")}
def normalize(data):
    rows=[]
    for e in data:
        sport=e["sport_key"].split("_")[0]
        if sport=="soccer":sport="football"
        for b in e.get("bookmakers",[]):
            r=dict(sport=sport,league=e["sport_title"],start=e["commence_time"],home=e["home_team"],away=e["away_team"],source="The Odds API",bookmaker=b["key"],snapshot=b.get("last_update") or "",phase="prematch",scope="full_game")
            for market in b["markets"]:
                o=market["outcomes"]; k=market["key"]; by={x["name"]:x for x in o}
                h=by.get(r["home"],{});a=by.get(r["away"],{})
                if k=="h2h":
                    r.update(home_odds=h.get("price"),away_odds=a.get("price"),draw_odds=by.get("Draw",{}).get("price"))
                elif k=="totals" and by.get("Over",{}).get("point")==by.get("Under",{}).get("point"):
                    r.update(total_line=by.get("Over",{}).get("point"),over_odds=by.get("Over",{}).get("price"),under_odds=by.get("Under",{}).get("price"))
                elif k=="spreads" and h.get("point") is not None and a.get("point")==-h["point"]:
                    r.update(home_handicap=h["point"],home_spread_odds=h.get("price"),away_spread_odds=a.get("price"))
            if pd.Timestamp(r["start"]) > pd.Timestamp.now(tz="UTC"):
                rows.append(r)
    return pd.DataFrame(rows,columns=FIELDS)
def current(key,sport_key,regions):
    data,remaining=fetch(f"/sports/{sport_key}/odds",key,regions=regions,markets="h2h,spreads,totals",oddsFormat="decimal")
    return normalize(data),remaining
