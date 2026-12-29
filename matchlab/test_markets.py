import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import markets as m
import pandas as pd
class Tests(unittest.TestCase):
 def test_history(self):
    d=pd.DataFrame([[gid,f'2026-01-0{gid}T{tm}:00:00Z','A',4,'Over/Under',s+' 210.5',1.9] for gid,tm in [(1,12),(2,16),(3,13),(4,13)] for s in ('Over','Under')],columns=['gid']+m.COL)
    d[m.COL[0]]=pd.to_datetime(d[m.COL[0]],utc=True)
    gs=pd.DataFrame([dict(game_id=i,start=f'2026-01-0{i}T15:00:00Z',status='FT',league_id=2 if i==3 else 1,home='H',away='A',home_score=110,away_score=103) for i in range(1,5)])
    q=m.pairs(d)
    self.assertEqual(m.history(q,gs,q.iloc[-1],0).ID.tolist(),[1])
    self.assertEqual(len(m.pairs(d.iloc[1:])),3)
 def test_cache(self):
    with tempfile.TemporaryDirectory() as td,patch.object(m.api,'fetch',return_value=({'get':'odds','response':[]},10)) as fn:
        for i in range(2):m.cached(Path(td)/'t.sqlite','demo','odds',{'league':12},600)
        self.assertEqual(fn.call_count,1)
 def test_migrate(self):
    import migrate
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'v2.sqlite';dst=Path(td)/'v3.sqlite';m.init(src)
        migrate.migrate(src,dst)
        with self.assertRaises(ValueError):migrate.migrate(src,dst)
