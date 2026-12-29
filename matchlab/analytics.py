import json,sqlite3,time,math
import pandas as pd
import api_sports_basketball as api
from sports_core import DB
TR='Europe/Istanbul'
PLAY='games/statistics/players'
def init(path=DB):
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE IF NOT EXISTS v5_box(gid INTEGER,tid INTEGER,pid INTEGER,raw TEXT,PRIMARY KEY(gid,tid,pid))')
        c.execute('CREATE TABLE IF NOT EXISTS v5_tables(tag TEXT PRIMARY KEY, stamp REAL, raw TEXT)')
def val(d,*names):
    for name in names:
        v=d
        for bit in name.split('.'):
            if not isinstance(v,dict):v=None;break
            v=v.get(bit)
        if v is not None and not isinstance(v,dict):return v
def num(v):
    try:
        x=float(v)
        return x if math.isfinite(x) and x>=0 else float('nan')
    except (ValueError,TypeError):return float('nan')
def minutes(v):
    if ':' not in str(v):return num(v)
    a,b=str(v).split(':',1)
    return num(a)+num(b)/60 if num(b)<60 else float('nan')
def player(d):
    s={**d,**(d.get('statistics') or {})} if isinstance(d.get('statistics'),dict) else d
    r=dict(gid=int(d['game']['id']),tid=int(d['team']['id']),pid=int(d['player']['id']),Oyuncu=d['player'].get('name') or str(d['player']['id']),Dakika=minutes(s.get('minutes')))
    for k,fields in {'Sayı':'points','Ribaund':'rebounds.total rebounds totReb','Asist':'assists','Çalma':'steals','Blok':'blocks','Kayıp':'turnovers turnovers.total turnovers_total turnovers_count turn_overs','Faul':'fouls.personal fouls personal_fouls','FGM':'field_goals.total field_goals.made field_goals.scored fgm','FGA':'field_goals.attempts field_goals.attempted fga','FTM':'free_throws.total free_throws.made free_throws.scored ftm','FTA':'free_throws.attempts free_throws.attempted fta','3PM':'threepoint_goals.total three_points.total three_points_goals.total three_points.made tpm'}.items():
        r[k]=num(val(s,*fields.split()))
    if r['FGA']<r['FGM'] or r['FTA']<r['FTM']:r['FGM']=r['FTM']=float('nan')
    r['EFF']=r['Sayı']+r['Ribaund']+r['Asist']+r['Çalma']+r['Blok']-r['Kayıp']-(r['FGA']-r['FGM'])-(r['FTA']-r['FTM'])
    r['EFF/36']=r['EFF']*36/r['Dakika'] if r['Dakika']>0 else float('nan')
    den=2*(r['FGA']+.44*r['FTA'])
    r['TS %']=100*r['Sayı']/den if den>0 else float('nan')
    return r
def save_box(items,allowed,path=DB):
    init(path);rows=[]
    for d in items:
        try:r=player(d)
        except (TypeError,ValueError,KeyError,AttributeError):continue
        if r['tid'] in allowed.get(r['gid'],[]):rows.append((r['gid'],r['tid'],r['pid'],json.dumps(d,ensure_ascii=False)))
    with sqlite3.connect(path) as c:c.executemany('INSERT OR REPLACE INTO v5_box VALUES (?,?,?,?)',rows)
    return len(rows)
def boxes(ids,path=DB):
    init(path);ids=list(map(int,ids))
    if not ids:return pd.DataFrame()
    with sqlite3.connect(path) as c:
        return pd.DataFrame([player(json.loads(x[0])) for x in c.execute('SELECT raw FROM v5_box WHERE gid IN ('+','.join('?'*len(ids))+')',ids)])
def history(g,v):
    ts=pd.to_datetime(g.start,utc=True,format='mixed').dt.tz_convert(TR)
    return g[(g.league_id==v.league_id)&g.status.isin(api.FINAL)&(ts<v.tr.normalize())].dropna(subset=['home_score','away_score']).sort_values('start',ascending=False)
def team(d,tid,site='Tümü'):
    z=d[(d.home_id==tid)|(d.away_id==tid)].copy()
    if site!='Tümü':z=z[z.home_id==tid] if site=='İç saha' else z[z.away_id==tid]
    h=z.home_id==tid
    z['Attı']=z.home_score.where(h,z.away_score);z['Yedi']=z.away_score.where(h,z.home_score)
    z['Rakip']=z.away.where(h,z.home);z['Toplam']=z['Attı']+z['Yedi']
    z['Tarih']=pd.to_datetime(z.start,utc=True,format='mixed').dt.tz_convert(TR).dt.strftime('%d.%m.%Y')
    z['Saha']=h.map({True:'İç',False:'Dış'})
    return z
def ranking(d):
    rows=[]
    for tid in set(d.home_id)|set(d.away_id):
        z=team(d,tid);r=z.iloc[0];w=int((z['Attı']>z.Yedi).sum());l=int((z['Attı']<z.Yedi).sum())
        rows.append({'Takım':r.home if tid==r.home_id else r.away,'O':len(z),'G':w,'M':l,'B':len(z)-w-l,'G %':100*w/len(z),'Attı':z['Attı'].sum(),'Yedi':z.Yedi.sum(),'Averaj':(z['Attı']-z.Yedi).sum()})
    return pd.DataFrame(rows).sort_values(['G %','Averaj'],ascending=False).reset_index(drop=True) if rows else pd.DataFrame()
def official(items):
    rows=[]
    for group in items:
        for r in group if isinstance(group,list) else [group]:
            if not isinstance(r,dict) or not val(r,'team.name'):continue
            rows.append({'Etap':val(r,'stage') or 'Genel','Grup':val(r,'group.name','group') or 'Genel','Sıra':r.get('position'),'Takım':val(r,'team.name'),'O':val(r,'games.played'),'G':val(r,'games.win.total','games.win'),'M':val(r,'games.lose.total','games.lose'),'Puan':val(r,'points.total','group.points','points'),'Attı':val(r,'points.for'),'Yedi':val(r,'points.against')})
    return pd.DataFrame(rows).dropna(axis=1,how='all')
def test_eff(d):
    z=d.sort_values('start').dropna(subset=['EFF']).copy()
    z['Önceki 5']=z.EFF.shift().rolling(5).mean()
    z['Mutlak hata']=(z.EFF-z['Önceki 5']).abs()
    return z
def periods(z):
    rows=[]
    for name,cols in [('İlk yarı',[1,2]),('İkinci yarı',[3,4])]+[(f'{i}. çeyrek',[i]) for i in range(1,5)]:
        x=z
        if len(cols)==1:x=x[(x.league_id!=116)&~x[['hq1','aq1','hq3','aq3']].eq(0).all(axis=1)]
        t=x[[f'{s}q{i}' for s in 'ha' for i in cols]].dropna().sum(axis=1)
        if len(t):rows.append({'Dönem':name,'Maç':len(t),'Ort. toplam':t.mean(),'Medyan':t.median(),'Standart sapma':t.std()})
    return pd.DataFrame(rows)
