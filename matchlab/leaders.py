"""Archive-based league leaders; no live-data claims."""
import pandas as pd
import numpy as np

def team_table(d,n):
    cols=['pts','fgm','fga','fg3m','fg3a','ftm','fta','orb','ast','tov','minutes']
    m=d.groupby(['game_id','date','team'],as_index=False)[cols].sum(min_count=1)
    # Complete paired box scores only; 240 minutes regulation, 25 per overtime.
    valid=m.minutes.ge(239)&((m.minutes-240).mod(25).le(1.1)|(m.minutes-240).mod(25).ge(23.9))
    m=m[valid].copy(); m=m[m.groupby('game_id').team.transform('size').eq(2)]
    m['allowed']=m.groupby('game_id').pts.transform('sum')-m.pts
    m['win']=(m.pts>m.allowed).astype(float);m['margin']=m.pts-m.allowed
    m=m.sort_values(['date','game_id']); rows=[]
    for team,g in m.groupby('team'):
        a=g.tail(n)
        if len(a)<n:continue
        s=a[cols].sum(); b=g.iloc[:-n].tail(n)
        rows.append(dict(team=team,n=len(a),last=a.date.max(),win=100*a.win.mean(),margin=a.margin.mean(),pts=a.pts.mean(),allowed=a.allowed.mean(),ts=50*s.pts/(s.fga+.44*s.fta),three=100*s.fg3m/s.fg3a if s.fg3a else np.nan,orb=a.orb.mean(),ast=a.ast.mean(),tov=a.tov.mean(),ft=100*s.ftm/s.fta if s.fta else np.nan,ratio=s.ast/s.tov if s.tov else np.nan,consistency=a.margin.std(),improve=a.margin.mean()-b.margin.mean() if len(b)==n else np.nan))
    return pd.DataFrame(rows)
