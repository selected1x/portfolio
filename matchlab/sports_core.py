"""Local, provider-neutral, descriptive sports research."""
from __future__ import annotations
import sqlite3, math, re, unicodedata
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import pandas as pd

DB = Path(__file__).with_name("multisport.sqlite")
SPORTS = ["basketball","football","tennis","icehockey","volleyball","handball","baseball","americanfootball","rugby","cricket","tabletennis","badminton","mma","boxing","esports","other"]
FIELDS = ["sport","league","start","home","away","home_score","away_score","source","bookmaker","snapshot","phase","scope","home_odds","draw_odds","away_odds","total_line","over_odds","under_odds","home_handicap","home_spread_odds","away_spread_odds"]
NUM = FIELDS[5:7]+FIELDS[12:]
REQUIRED = ["sport","league","start","home","away","source","scope"]
ODDS = ["home_odds","draw_odds","away_odds","over_odds","under_odds","home_spread_odds","away_spread_odds"]
ALIASES = {"start":["date","datetime","commence_time","gameDateTimeEst","MatchDate","gameday"],"home":["HomeTeam","home_team","hometeam","hometeamName"],"away":["AwayTeam","away_team","awayteam","awayteamName"],"home_score":["FTHG","FTHome","homeScore","hometeamScore","home_points"],"away_score":["FTAG","FTAway","awayScore","awayteamScore","away_points"],"league":["Division","Div","competition"],"home_odds":["B365H","OddHome"],"draw_odds":["B365D","OddDraw"],"away_odds":["B365A","OddAway"]}
def clean(v):
    return "" if pd.isna(v) else str(v).strip()
def norm(v):
    return re.sub(r"[^\w]+","",unicodedata.normalize("NFKC",str(v)).casefold())
def iso(v, tz="Europe/Istanbul", dayfirst=False):
    if not clean(v): return ""
    d=pd.to_datetime(v,dayfirst=dayfirst,errors="coerce")
    if pd.isna(d): raise ValueError("invalid date")
    if d.tzinfo is None: d=d.tz_localize(tz,ambiguous="raise",nonexistent="raise")
    return d.tz_convert("UTC").isoformat()
def number(v):
    if not clean(v): return None
    n=float(str(v).replace(",","."))
    if not math.isfinite(n): raise ValueError("nonfinite")
    return n
def init(path=DB):
    with sqlite3.connect(path) as c:
        cols=", ".join(f'"{x}" '+("REAL" if x in NUM else "TEXT") for x in FIELDS)
        c.execute(f"CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, {cols})")
        c.execute("CREATE INDEX IF NOT EXISTS idx_sport_league_start ON records(sport,league,start)")
def identity(r):
    return "|".join(norm(r[x]) if x not in ("start","snapshot") else r[x] for x in ["sport","league","start","home","away","source","bookmaker","snapshot","phase","scope"])+f"|{r['total_line']}|{r['home_handicap']}"
def import_rows(df, defaults=None, timezone_name="Europe/Istanbul", dayfirst=False, path=DB):
    defaults=defaults or {}; init(path); rows=[]; errors=[]
    for i, raw in enumerate(df.to_dict("records"),2):
        try:
            r={x:clean(raw.get(x)) or clean(defaults.get(x)) for x in FIELDS}
            if any(not r[x] for x in REQUIRED): raise ValueError("zorunlu alan boş")
            if r["sport"] not in SPORTS: raise ValueError("spor kodu geçersiz")
            if norm(r["home"])==norm(r["away"]): raise ValueError("aynı rakip")
            r["start"]=iso(r["start"],timezone_name,dayfirst)
            r["snapshot"]=iso(r["snapshot"],timezone_name,dayfirst) if r["snapshot"] else ""
            if r["snapshot"] and r["snapshot"]>=r["start"]: raise ValueError("maç sonrası oran")
            for x in NUM:r[x]=number(r[x])
            if any(r[x] is not None and r[x]<=1 for x in ODDS):raise ValueError("decimal oran 1'den büyük olmalı")
            if (r["home_score"] is None)!=(r["away_score"] is None):raise ValueError("tek taraflı skor")
            if any(r[x] is not None and (r[x]<0 or r[x]%1) for x in ["home_score","away_score"]):raise ValueError("geçersiz skor")
            if any(r[x] is not None for x in ODDS) and not r["bookmaker"]:raise ValueError("oran kaynağı/bookmaker gerekli")
            if any(r[x] is not None for x in ["over_odds","under_odds"]) and (r["total_line"] is None or r["total_line"]<=0):raise ValueError("toplam çizgisi gerekli")
            if any(r[x] is not None for x in ["home_spread_odds","away_spread_odds"]) and r["home_handicap"] is None:raise ValueError("handikap gerekli")
            if r["phase"] not in ("","opening","closing","prematch","unknown"):raise ValueError("faz geçersiz")
            rows.append((identity(r),*(r[x] for x in FIELDS)))
        except Exception as e:errors.append((i,str(e)))
    cols=", ".join(FIELDS)
    update=", ".join(f"{x}=COALESCE(excluded.{x},records.{x})" for x in NUM)
    with sqlite3.connect(path) as c:
        c.executemany(f"INSERT INTO records(id,{cols}) VALUES({','.join(['?']*(len(FIELDS)+1))}) ON CONFLICT(id) DO UPDATE SET {update}",rows)
    return len(rows),errors
def load(path=DB):
    init(path)
    with sqlite3.connect(path) as c:d=pd.read_sql_query("SELECT * FROM records",c)
    from api_sports_basketball import analysis_rows
    provider=analysis_rows(path)
    if not provider.empty:
        # Reindex and preserve numerical dtype across missing quote fields.
        d=provider.copy() if d.empty else pd.concat([d,provider],ignore_index=True)
        for col in NUM:d[col]=pd.to_numeric(d[col],errors="coerce")
    if d.empty:return d
    # Match only identical event identity. No fuzzy team/date joins.
    keys=["sport","league","scope","start","home","away"]
    scores=d[d.home_score.notna() & d.away_score.notna()][keys+["home_score","away_score"]].drop_duplicates()
    scores=scores[~scores.duplicated(keys,keep=False)]
    m=d.merge(scores,on=keys,how="left",suffixes=("","_linked"),validate="many_to_one")
    for k in ("home_score","away_score"):
        m[k]=m[k].fillna(m[k+"_linked"])
    return m.drop(columns=["home_score_linked","away_score_linked"])
def completed(df,selected):
    # Conservative date cutoff: exclude entire Istanbul date of target.
    cutoff=pd.Timestamp(selected["start"]).tz_convert("Europe/Istanbul").normalize().tz_convert("UTC")
    d=df[(df.sport==selected["sport"]) & (df.league==selected["league"]) & (df.scope==selected["scope"])].copy()
    return d[(pd.to_datetime(d.start,utc=True)<cutoff)&d.home_score.notna()&d.away_score.notna()]
def unique_games(df):
    if df.empty:return df
    d=df.copy()
    d["_game"]=d.apply(lambda r:"|".join([str(r.start)[:10],norm(r.home),norm(r.away)]),axis=1)
    # Conflicting scores are excluded rather than chosen silently.
    conflicts=d.groupby("_game")[["home_score","away_score"]].nunique().max(axis=1)
    return d[~d._game.isin(conflicts[conflicts>1].index)].sort_values("snapshot").drop_duplicates("_game",keep="last")
def profile(df, target, market, tolerance=.15, line_tol=0):
    d=completed(df,target)
    d=d[(d.source==target["source"]) & (d.bookmaker==target["bookmaker"]) & (d.phase==target["phase"])]
    keys={"winner":["home_odds","away_odds"],"total":["over_odds","under_odds"],"spread":["home_spread_odds","away_spread_odds"]}[market]
    if market=="winner" and pd.notna(target.get("draw_odds")): keys+=["draw_odds"]
    if any(pd.isna(target.get(k)) for k in keys):return d.iloc[:0]
    if market=="winner" and "draw_odds" not in keys:d=d[d.draw_odds.isna()]
    for k in keys:d=d[d[k].between(target[k]-tolerance,target[k]+tolerance)]
    line={"total":"total_line","spread":"home_handicap"}.get(market)
    if line:
        if pd.isna(target.get(line)):return d.iloc[:0]
        d=d[d[line].between(target[line]-line_tol,target[line]+line_tol)]
    return unique_games(d)
def outcomes(d,target,market):
    if d.empty:return {}
    s=d.home_score-d.away_score
    if market=="total":s=d.home_score+d.away_score-float(target["total_line"])
    if market=="spread":s=s+float(target["home_handicap"])
    a,b,c=int((s>0).sum()),int((s==0).sum()),int((s<0).sum())
    labels={"winner":("Ev","Berabere","Dep."),"total":("Üst","Tam çizgi","Alt"),"spread":("Ev çizgiyi geçti","Tam çizgi","Dep. çizgiyi geçti")}[market]
    return dict(zip(labels,(a,b,c)))
def form(d,team,n=10):
    d=unique_games(d); t=norm(team)
    if d.empty:return d
    d=d[d.home.map(norm).eq(t)|d.away.map(norm).eq(t)].sort_values("start",ascending=False).head(n).copy()
    home=d.home.map(norm).eq(t)
    d["attı"]=d.home_score.where(home,d.away_score);d["yedi"]=d.away_score.where(home,d.home_score)
    return d
