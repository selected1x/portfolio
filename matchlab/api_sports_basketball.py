"""API-Sports Basketball: local fixtures, season scores and raw odds snapshots."""
from __future__ import annotations
from datetime import datetime, timezone
import json, re, sqlite3, math
import pandas as pd

BASE="https://v1.basketball.api-sports.io"
SOURCE="API-Sports Basketball"
FINAL={"FT","AOT"}
# Dashboard's text copier omits separators and quotes from keys. Parse only data, never eval.
TOKEN=re.compile(r'"(?:\\.|[^"\\])*"|[{}\[\]:,]|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_][\w-]*')
def parse_dashboard(text):
    text=text.strip().lstrip("\ufeff")
    if text.startswith("Response |"):
        text=text.partition("\n")[2].strip()
    try: return json.loads(text)
    except json.JSONDecodeError: pass
    tokens=[];pos=0
    for m in TOKEN.finditer(text):
        if text[pos:m.start()].strip():raise ValueError("Beklenmeyen metin biçimi.")
        tokens.append(m.group());pos=m.end()
    if text[pos:].strip():raise ValueError("Beklenmeyen metin sonu.")
    it=iter(tokens); t=next(it,None)
    def take():
        nonlocal t
        old=t;t=next(it,None)
        if old is None:raise ValueError("Eksik dashboard yanıtı.")
        return old
    def parse():
        if t=="{":
            take();out={}
            while t!="}":
                k=take();k=json.loads(k) if k.startswith('"') else k
                if take()!=":":raise ValueError("Alan ayırıcı eksik.")
                if k in out:raise ValueError("Tekrarlı alan.")
                out[k]=parse()
                if t==",":take()
            take();return out
        if t=="[":
            take();out=[]
            while t!="]":
                out.append(parse())
                if t==",":take()
            take();return out
        return json.loads(take())
    result=parse()
    if t is not None:raise ValueError("Beklenmeyen ek metin.")
    return result
def response(payload, endpoint):
    if not isinstance(payload,dict) or payload.get("get")!=endpoint:raise ValueError(f"Beklenen yanıt: {endpoint}")
    if payload.get("errors"):raise ValueError("API hata döndürdü: "+str(payload["errors"])[:300])
    items=payload.get("response")
    if not isinstance(items,list):raise ValueError("Yanıt liste değil.")
    if isinstance(payload.get("results"),int) and payload["results"]!=len(items):raise ValueError("Yanıt eksik / kopya kesilmiş.")
    return items
def fetch(key, endpoint, **params):
    import requests
    if not key.strip():raise ValueError("API anahtarı gerekli.")
    if endpoint not in {"games","leagues","odds","bets","bookmakers","games/statistics/players","standings"}:raise ValueError("Geçersiz endpoint.")
    try:r=requests.get(BASE+"/"+endpoint,headers={"x-apisports-key":key.strip()},params=params,timeout=45)
    except requests.RequestException:raise RuntimeError("API ağ hatası.") from None
    if not r.ok:raise RuntimeError(f"API HTTP {r.status_code}; anahtar, kota veya erişim planını kontrol et.")
    try:data=r.json()
    except ValueError:raise RuntimeError("API JSON döndürmedi.") from None
    if data.get("errors"):
        raise RuntimeError("API hatası: "+str(data["errors"]).replace(key.strip(),"[gizlendi]")[:300])
    if endpoint=="games/statistics/players" and data.get("get")=="games":data["get"]=endpoint
    if endpoint in ("games/statistics/players","standings"):
        if not isinstance(data.get("response"),list):raise ValueError("Liste bekleniyordu.")
    else:response(data,endpoint)
    return data,r.headers.get("x-ratelimit-requests-remaining","bilinmiyor")
def setup(path):
    with sqlite3.connect(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS basketball_api_games(game_id INTEGER PRIMARY KEY, start TEXT NOT NULL, league_id INTEGER, league TEXT, country TEXT, season TEXT, home_id INTEGER, away_id INTEGER, home TEXT, away TEXT, status TEXT, home_score INTEGER, away_score INTEGER, hq1 INTEGER, hq2 INTEGER, hq3 INTEGER, hq4 INTEGER, hot INTEGER, aq1 INTEGER, aq2 INTEGER, aq3 INTEGER, aq4 INTEGER, aot INTEGER, observed TEXT, raw_json TEXT)""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_bb_start ON basketball_api_games(start)")
        c.execute("""CREATE TABLE IF NOT EXISTS basketball_api_odds (game_id INTEGER, observed TEXT, raw_json TEXT, PRIMARY KEY(game_id,observed))""")
def normalize(g,observed):
    l=g["league"];c=g["country"];h=g["teams"]["home"];a=g["teams"]["away"]
    date=pd.Timestamp(g["date"])
    if date.tzinfo is None:raise ValueError("Saat dilimi belirtilmemiş.")
    date=date.tz_convert("UTC").isoformat()
    def points(obj,name):
        v=obj.get(name)
        if v is None:return None
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0 or v%1:raise ValueError("Geçersiz skor.")
        return int(v)
    s=g.get("scores") or {};hs=s.get("home") or {};aw=s.get("away") or {}
    status=g["status"]["short"]
    return (int(g["id"]),date,int(l["id"]),str(l["name"]),str(c["name"]),str(l["season"]),int(h["id"]),int(a["id"]),str(h["name"]),str(a["name"]),status,
        points(hs,"total"),points(aw,"total"),*(points(hs,k) for k in ("quarter_1","quarter_2","quarter_3","quarter_4","over_time")),*(points(aw,k) for k in ("quarter_1","quarter_2","quarter_3","quarter_4","over_time")),observed,json.dumps(g,ensure_ascii=False))
def upsert_games(payload,path):
    items=response(payload,"games");setup(path)
    observed=datetime.now(timezone.utc).isoformat()
    rows=[];errors=[]
    for g in items:
        try:rows.append(normalize(g,observed))
        except (KeyError,TypeError,ValueError) as e:errors.append((g.get("id") if isinstance(g,dict) else None,str(e)))
    columns="game_id,start,league_id,league,country,season,home_id,away_id,home,away,status,home_score,away_score,hq1,hq2,hq3,hq4,hot,aq1,aq2,aq3,aq4,aot,observed,raw_json"
    # Do not regress completed games from stale fixture exports.
    updates=",".join(f"{x}=excluded.{x}" for x in columns.split(",") if x!="game_id")
    with sqlite3.connect(path) as c:
        c.executemany(f"INSERT INTO basketball_api_games ({columns}) VALUES ({','.join(['?']*25)}) ON CONFLICT(game_id) DO UPDATE SET {updates} WHERE NOT (basketball_api_games.status IN ('FT','AOT') AND excluded.status NOT IN ('FT','AOT')) AND NOT (basketball_api_games.status NOT IN ('NS') AND excluded.status='NS')",rows)
    return len(rows),errors
def games(path):
    setup(path)
    with sqlite3.connect(path) as c:return pd.read_sql_query("SELECT * FROM basketball_api_games ORDER BY start",c)
def league_label(row):return f"{row['country']} / {row['league']} [{row['league_id']}]"
def analysis_rows(path):
    # Existing archive remains untouched; canonical provider rows are projected on read.
    from sports_core import FIELDS
    result=[]
    for row in games(path).to_dict("records"):
        status=row["status"]
        if status not in FINAL|{"NS"}:continue
        base=dict(id=f"api-basketball:{row['game_id']}",sport="basketball",league=league_label(row),start=row["start"],home=row["home"],away=row["away"],source=SOURCE,bookmaker="",snapshot="",phase="unknown")
        final=status in FINAL and pd.notna(row["home_score"]) and pd.notna(row["away_score"])
        if status in FINAL and not final:continue
        def add(scope,h,a):
            result.append(dict(base,id=base["id"]+":"+scope,scope=scope,home_score=h,away_score=a))
        add("full_game",row["home_score"] if final else None,row["away_score"] if final else None)
        if final:
            # Some two-half competitions (e.g. men's NCAA) put half scores
            # in Q2/Q4 and literal zero placeholders in Q1/Q3. Never treat
            # these placeholders as genuine quarters.
            half_format=(row["league_id"]==116 or all(row[k]==0 for k in ("hq1","hq3","aq1","aq3")))
            if not half_format:
                for i,name in enumerate(("first_quarter","second_quarter","third_quarter","fourth_quarter"),1):
                    h,a=row[f"hq{i}"],row[f"aq{i}"]
                    if pd.notna(h) and pd.notna(a):add(name,h,a)
            for count,name in ((2,"first_half"),(4,"regulation")):
                h=[row[f"hq{i}"] for i in range(1,count+1)];a=[row[f"aq{i}"] for i in range(1,count+1)]
                if all(pd.notna(v) for v in h+a):add(name,sum(h),sum(a))
    return pd.DataFrame(result,columns=["id"]+FIELDS)
def store_odds(payload,path):
    items=response(payload,"odds");setup(path)
    observed=datetime.now(timezone.utc).isoformat();rows=[]
    for item in items:
        g=item.get("game") or {}; gid=g.get("id") or item.get("game_id")
        if gid is not None:rows.append((int(gid),observed,json.dumps(item,ensure_ascii=False)))
    if items and not rows:raise ValueError("Oran yanıtında maç ID alanı doğrulanamadı.")
    with sqlite3.connect(path) as c:c.executemany("INSERT OR REPLACE INTO basketball_api_odds VALUES (?,?,?)",rows)
    return len(rows)
def raw_odds(path,game_id):
    setup(path)
    with sqlite3.connect(path) as c:return pd.read_sql_query("SELECT observed,raw_json FROM basketball_api_odds WHERE game_id=? ORDER BY observed DESC",c,params=(int(game_id),))
def odds_table(raw):
    rows=[]
    for record in raw.to_dict("records"):
        item=json.loads(record["raw_json"])
        for book in item.get("bookmakers",[]):
            for bet in book.get("bets",[]):
                for value in bet.get("values",[]):
                    rows.append({"Alındığı zaman (UTC)":record["observed"],"Bookmaker":book.get("name"),"Piyasa ID":bet.get("id"),"Piyasa":bet.get("name"),"Seçenek":value.get("value"),"Oran":value.get("odd")})
    return pd.DataFrame(rows)
