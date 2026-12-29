"""Experimental historical momentum, version 1.0. No future games."""
import numpy as np
import pandas as pd

def prepare(d):
    d=d.copy()
    d['date']=pd.to_datetime(d.game_date,errors='coerce')
    cols=['pts','fgm','fga','fta','ftm','orb','drb','stl','ast','blk','pf','tov','minutes','fg3a']
    for c in cols:d[c]=pd.to_numeric(d[c],errors='coerce')
    d=d.dropna(subset=['date','player_id']+cols).query('minutes > 0').drop_duplicates(['game_id','player_id'],keep=False)
    d['GS']=d.pts+.4*d.fgm-.7*d.fga-.4*(d.fta-d.ftm)+.7*d.orb+.3*d.drb+d.stl+.7*d.ast+.7*d.blk-.4*d.pf-d.tov
    d['GS36']=36*d.GS/d.minutes
    return d.sort_values(['date','game_id'])

def summary(x):
    m=x.minutes.sum(); shots=(x.fga+.44*x.fta).sum()
    return dict(n=len(x),minutes=x.minutes.mean(),pts=x.pts.mean(),gs36=36*x.GS.sum()/m,ts=50*x.pts.sum()/shots if shots else np.nan,pts36=36*x.pts.sum()/m,ast36=36*x.ast.sum()/m,tov36=36*x.tov.sum()/m,fg3a36=36*x.fg3a.sum()/m)

def evaluate(x,n=5,refn=20,threshold=15):
    if len(x)<n+10:return None
    a=x.tail(n);b=x.iloc[:-n].tail(refn)
    if a.minutes.sum()<n*15 or b.minutes.sum()<len(b)*15:return None
    A,B=summary(a),summary(b)
    delta=A['gs36']-B['gs36']; scale=max(5,abs(B['gs36'])); score=100*delta/scale
    up=int((a.GS36>B['gs36']).sum());down=int((a.GS36<B['gs36']).sum());need=int(np.ceil(n*.6))
    state='ON FIRE' if score>=threshold and up>=need else 'COLD STREAK' if score<=-threshold and down>=need else 'STABLE'
    # Exact symmetric decomposition of points/game = minutes/game * points/minute.
    r1=A['pts36']/36;r0=B['pts36']/36;m1=A['minutes'];m0=B['minutes']
    return dict(player=x.player.iloc[-1],player_id=x.player_id.iloc[-1],team=x.team.iloc[-1],date=x.date.iloc[-1],state=state,score=score,delta=delta,up=up,down=down,n=n,ref_n=len(b),recent=A,reference=B,minutes_effect=(m1-m0)*(r1+r0)/2,rate_effect=(r1-r0)*(m1+m0)/2,trend=a.GS36.tolist())

def wall(d,cutoff,n=5,refn=20,threshold=15):
    x=d[d.date<=pd.Timestamp(cutoff)]
    return [r for _,g in x.groupby('player_id') if (r:=evaluate(g,n,refn,threshold)) is not None]
