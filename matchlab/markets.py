import sqlite3, re, math, json
from datetime import datetime,timezone
import pandas as pd
import api_sports_basketball as api
COL=['Alındığı zaman (UTC)','Bookmaker','Piyasa ID','Piyasa','Seçenek','Oran']
SCOPES=['Maç','İlk yarı','İkinci yarı','1. çeyrek','2. çeyrek','3. çeyrek','4. çeyrek']
TYPES={}
for kind,ids in [('Toplam',[4,5,31,16,45,46,47]),('Handikap',[3,10,49,17,110,111,33]),('Ev toplamı',[28,20,50,23,52,54,56]),('Dep. toplamı',[29,21,51,24,53,55,57]),('Üç sonuç',[1,8,30,14,38,39,40]),('İki sonuç',[2,18,None,19,84,81,82])]:
    for i,mid in enumerate(ids):
        if mid:TYPES[mid]=(kind,i)
def init(path):
    api.setup(path)
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE IF NOT EXISTS csv_prices(gid INTEGER, observed TEXT, book TEXT, mid INTEGER, name TEXT, selection TEXT, price REAL, PRIMARY KEY(gid,observed,book,mid,selection))')
        c.execute('CREATE TABLE IF NOT EXISTS bb_cache(query TEXT PRIMARY KEY, at REAL, payload TEXT)')
def save_csv(path,gid,d):
    init(path)
    if not set(COL)<=set(d):raise ValueError('V2 ham oran CSV başlıkları eksik.')
    rows=[]
    for ts,b,m,n,s,p in d[COL].itertuples(index=False,name=None):
        ts=pd.Timestamp(ts)
        if ts.tzinfo is None or not math.isfinite(float(p)) or float(p)<=0 or any(pd.isna(v) for v in (b,m,n,s)):raise ValueError('Eksik veya geçersiz CSV alanı.')
        rows.append((int(gid),ts.tz_convert('UTC').isoformat(),str(b),int(m),str(n),str(s),float(p)))
    with sqlite3.connect(path) as c:
        c.executemany('INSERT OR IGNORE INTO csv_prices VALUES (?,?,?,?,?,?,?)',rows)
        return c.total_changes
def read(path):
    init(path)
    with sqlite3.connect(path) as c:
        rows=c.execute('SELECT * FROM csv_prices').fetchall()
        for gid,obs,raw in c.execute('SELECT game_id,observed,raw_json FROM basketball_api_odds'):
            for b in json.loads(raw).get('bookmakers') or []:
                for bet in b.get('bets') or []:
                    for v in bet.get('values') or []:
                        rows.append((gid,obs,b.get('name'),bet.get('id'),bet.get('name'),v.get('value'),v.get('odd')))
    d=pd.DataFrame(rows,columns=['gid']+COL)
    d[COL[0]]=pd.to_datetime(d[COL[0]],format='mixed',utc=True,errors='coerce')
    for k in ('Oran','Piyasa ID'):d[k]=pd.to_numeric(d[k],errors='coerce')
    return d.drop_duplicates()
def pairs(d):
    pools={}
    for gid,ts,book,mid,name,sel,p in d.itertuples(index=False,name=None):
        if mid not in TYPES or not math.isfinite(p) or p<=1 or pd.isna(ts) or not book:continue
        kind,period=TYPES[mid]
        match=re.fullmatch(r'(Home|Away|Draw|Over|Under)(?:\s+([+-]?\d+(?:\.\d+)?))?',str(sel).strip())
        if not match:continue
        side,ln=match.groups()
        sides=('Home','Draw','Away') if kind=='Üç sonuç' else ('Home','Away') if kind in ('İki sonuç','Handikap') else ('Over','Under')
        if side not in sides or ((ln is None)!=(kind in ('İki sonuç','Üç sonuç'))):continue
        line=float(ln) if ln is not None else None
        if line is not None and (not math.isfinite(line) or line*2%1 or (kind!='Handikap' and line<=0)):continue
        k=(gid,ts,book,int(mid),line,sides)
        pools.setdefault(k,{}).setdefault(side,set()).add(p)
    out=[]
    for (gid,ts,book,mid,line,sides),v in pools.items():
        if any(len(v.get(s,[]))!=1 for s in sides):continue
        prices=[next(iter(v[s])) for s in sides]
        mass=sum(1/p for p in prices)
        out.append([gid,ts,book,mid,line,*[prices[0],prices[-1],prices[1] if len(sides)==3 else None],100/prices[0]/mass,100*(mass-1)])
    return pd.DataFrame(out,columns=['gid','ts','Kaynak','ID','Çizgi','Ev / Üst','Dep. / Alt','X','İlk seçenek %','Marj %'])
def score(g,mid,reg):
    if g.status not in api.FINAL:return None
    kind,i=TYPES[mid]
    if i==0 and not reg and mid!=1:vals=[g.home_score,g.away_score]
    else:
        ids=[[1,2,3,4],[1,2],[3,4],[1],[2],[3],[4]][i]
        if i>=3 and (g.league_id==116 or all(g[k]==0 for k in ['hq1','hq3','aq1','aq3'])):return None
        vals=[sum(g[f'{s}q{j}'] if pd.notna(g[f'{s}q{j}']) else float('nan') for j in ids) for s in 'ha']
    if any(pd.isna(v) for v in vals):return None
    a,b=vals
    return {'Ev toplamı':a,'Dep. toplamı':b,'Toplam':a+b}.get(kind,a-b)
def history(q,games,t,tol,reg=False):
    gs=games.set_index('game_id')
    if t.gid not in gs.index:return pd.DataFrame()
    target=gs.loc[t.gid];start=pd.Timestamp(target.start)
    cut=min(t.ts,start).tz_convert('Europe/Istanbul').normalize().tz_convert('UTC')
    x=q[(q.ID==t.ID)&(q.Kaynak==t.Kaynak)&(q.gid!=t.gid)].copy()
    if pd.notna(t['Çizgi']):x=x[x['Çizgi']==t['Çizgi']]
    x=x.join(gs[['start','league_id']],on='gid')
    kick=pd.to_datetime(x.start,utc=True,format='mixed')
    x=x[(x.league_id==target.league_id)&(x.ts<kick)&(kick<cut)]
    x=x.sort_values('ts').drop_duplicates('gid',keep='last')
    for key in ['Ev / Üst','Dep. / Alt','X']:
        if pd.notna(t[key]):x=x[(x[key]-t[key]).abs()<=tol+1e-10]
    kind=TYPES[t.ID][0];res=[]
    for gid in x.gid:
        g=gs.loc[gid];s=score(g,t.ID,reg)
        if s is None:continue
        if kind=='Handikap':s+=t['Çizgi']
        elif pd.notna(t['Çizgi']):s-=t['Çizgi']
        labels=('Üst','Alt') if 'toplam' in kind.lower() else ('Ev','Dep.')
        res.append([gid,g.start,g.home,g.away,labels[0] if s>0 else labels[1] if s<0 else 'Eşit'])
    return pd.DataFrame(res,columns=['ID','UTC','Ev','Dep.','Sonuç'])
def cached(path,key,endpoint,params,ttl,force=False):
    init(path)
    if not key.strip():raise ValueError('API-Sports anahtarını gir.')
    tag=json.dumps([endpoint,params],sort_keys=True)
    now=datetime.now(timezone.utc).timestamp()
    with sqlite3.connect(path) as c:
        old=c.execute('SELECT at,payload FROM bb_cache WHERE query=?',(tag,)).fetchone()
        if old and now-old[0]<ttl and not force:return json.loads(old[1]),'önbellek'
        data,rem=api.fetch(key,endpoint,**params)
        if endpoint=='games':api.upsert_games(data,path)
        else:api.store_odds(data,path)
        c.execute('INSERT OR REPLACE INTO bb_cache VALUES(?,?,?)',(tag,now,json.dumps(data)))
    return data,f'kalan istek {rem}'
