import unittest
import pandas as pd
import analytics as a
class Tests(unittest.TestCase):
 def test_eff(self):
    d=dict(game={'id':1},team={'id':2},player={'id':3,'name':'A'},minutes='18:30',points=20,assists=4,blocks=1,steals=1,rebounds={'total':6},turnovers=2,field_goals={'total':7,'attempts':14},free_throws={'total':4,'attempts':6})
    self.assertEqual(a.player(d)['EFF'],21)
    self.assertEqual(a.player(d)['Dakika'],18.5)
    del d['steals'];self.assertTrue(pd.isna(a.player(d)['EFF']))
 def test_no_leak(self):
    z=a.test_eff(pd.DataFrame({'start':range(6),'EFF':[1,2,3,4,5,11]}))
    self.assertEqual(z.iloc[-1]['Mutlak hata'],8)
 def test_standings(self):
    self.assertEqual(a.official([[dict(position=1,team={'name':'Test'},games={'win':{'total':7}})]]).iloc[0]['G'],7)
 def test_ranking(self):
    g=pd.DataFrame([dict(start='2026-01-01',home_id=1,away_id=2,home='A',away='B',home_score=100,away_score=90)])
    self.assertEqual(a.ranking(g).iloc[0]['Takım'],'A')
