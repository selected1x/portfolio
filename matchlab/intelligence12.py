from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
ROOT=Path(__file__).parent

def api_archive(path=ROOT/'multisport.sqlite'):
    if not path.exists(): return pd.DataFrame()
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as c:
        if not c.execute("select 1 from sqlite_master where name='basketball_api_games'").fetchone():return pd.DataFrame()
        return pd.read_sql_query('select game_id,start,league_id,home,away,status,home_score,away_score,hq1,hq2,hq3,hq4,aq1,aq2,aq3,aq4,observed from basketball_api_games',c)

def quarters(g,team,cutoff,n=20,venue='Tümü',opponent=None):
    if g.empty:return pd.DataFrame(columns=['date','opponent','quarter','scored','allowed'])
    d=g.copy();d['date']=pd.to_datetime(d.start,utc=True,errors='coerce'); cutoff=pd.to_datetime(cutoff,utc=True)
    d=d[(d.date<cutoff)&d.status.isin(['FT','AOT'])&(d.league_id==12)&((d.home==team)|(d.away==team))]
    if venue=='Ev':d=d[d.home==team]
    if venue=='Deplasman':d=d[d.away==team]
    if opponent:d=d[(d.home==opponent)|(d.away==opponent)]
    d=d.sort_values('date',ascending=False).drop_duplicates('game_id')
    qcols=[f'{side}q{i}' for side in ('h','a') for i in range(1,5)]
    d[qcols]=d[qcols].apply(pd.to_numeric,errors='coerce')
    d=d[d[qcols].notna().all(axis=1)&d[qcols].ge(0).all(axis=1)]
    if n is not None:d=d.head(n)
    rows=[]
    for r in d.itertuples():
        h=r.home==team
        for i in range(1,5):
            a,b=getattr(r,f'hq{i}'),getattr(r,f'aq{i}')
            if pd.notna(a) and pd.notna(b) and a>=0 and b>=0:
                rows.append((r.date,r.away if h else r.home,f'Q{i}',a if h else b,b if h else a))
    return pd.DataFrame(rows,columns=['date','opponent','quarter','scored','allowed'])

def quarter_summary(d):
    if d.empty:return pd.DataFrame()
    x=d.assign(margin=d.scored-d.allowed,win=(d.scored>d.allowed)*100)
    return x.groupby('quarter').agg(n=('scored','size'),scored=('scored','mean'),allowed=('allowed','mean'),margin=('margin','mean'),win_pct=('win','mean'),sd=('scored','std'),median=('scored','median'),minimum=('scored','min'),maximum=('scored','max')).reset_index()

def players(path=ROOT/'box_scores.csv'):
    d=pd.read_csv(path);d=d.drop_duplicates(['game_id','player_id'],keep=False);d=d[d.minutes.gt(0)].copy()
    for c in ['pts','fga','fta','fgm','fg3m','fg3a','orb','drb','trb','ast','stl','blk','tov','minutes']:d[c]=pd.to_numeric(d[c],errors='coerce')
    d['TS']=100*d.pts/(2*(d.fga+.44*d.fta)).replace(0,np.nan)
    d['eFG']=100*(d.fgm+.5*d.fg3m)/d.fga.replace(0,np.nan)
    d['EFF']=d.pts+d.trb+d.ast+d.stl+d.blk-(d.fga-d.fgm)-(d.fta-d.ftm)-d.tov
    d['game_date']=pd.to_datetime(d.game_date,errors='coerce');return d

def player_summary(d):
    cols=['pts','fga','fta','fgm','fg3m','minutes','trb','ast']
    x=d.groupby(['player_id','player']).agg(n=('game_id','nunique'),**{c:(c,lambda v:v.sum(min_count=1)) for c in cols}).reset_index()
    x['TS']=100*x.pts/(2*(x.fga+.44*x.fta)).replace(0,np.nan);x['eFG']=100*(x.fgm+.5*x.fg3m)/x.fga.replace(0,np.nan)
    x['PTS36']=36*x.pts/x.minutes.replace(0,np.nan);x['PPG']=x.pts/x.n;return x

def elo(g,k=20):
    ratings={};out=[]
    for day,batch in g.sort_values('dt').groupby('dt'):
        delta={}
        for r in batch.itertuples():
            h,a=ratings.get(r.h,1500),ratings.get(r.a,1500);p=1/(1+10**((a-h-65)/400));y=int(r.hs>r.vs)
            out.append((day,p,y));change=k*(y-p);delta[r.h]=delta.get(r.h,0)+change;delta[r.a]=delta.get(r.a,0)-change
        for t,v in delta.items():ratings[t]=ratings.get(t,1500)+v
    return pd.DataFrame(out,columns=['date','p','y'])
