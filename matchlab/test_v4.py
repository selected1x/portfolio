from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import pandas as pd
import bulletin as b
class TestV4(TestCase):
 def setUp(self):
    t=TemporaryDirectory();self.addCleanup(t.cleanup);self.path=Path(t.name)/'test.sqlite'
    ts=pd.Timestamp.now(tz=b.TR)+pd.Timedelta(days=1)
    self.day=ts.date()
    self.gs=[dict(id=i,date=ts.isoformat(),status={'short':'NS' if i!=4 else 'FT'},teams={'home':dict(id=1,name='A'),'away':dict(id=2,name='B')},country=dict(name='USA'),league=dict(id=12 if i!=3 else 9,name='NBA',season='2026')) for i in range(1,5)]
 def fake(self,key,endpoint,**params):
    assert 'season' not in params
    res=self.gs if endpoint=='games' else [dict(game=dict(id=params['game']),bookmakers=[dict(name='test',bets=[dict(id=2,name='Home/Away',values=[dict(value='Home',odd=1.5),dict(value='Away',odd=2.1)])])])]
    return dict(get=endpoint,response=res),'12'
 @patch('bulletin.time.sleep')
 def test_refresh(self,sleep):
    with patch.object(b.api,'fetch',side_effect=self.fake) as f:
        b.sync(self.path,'abc',self.day,12,2)
        self.assertEqual(f.call_count,2)
        b.sync(self.path,'abc',self.day,12,2)
        self.assertEqual(f.call_count,3)
        b.sync(self.path,'abc',self.day,12,2)
        self.assertEqual(f.call_count,3)
        view=b.overview(b.fixtures(self.path,self.day,12),b.m.read(self.path))
        self.assertEqual(view.Kaynak.sum(),2)
 @patch('bulletin.time.sleep')
 def test_zero(self,sleep):
    with patch.object(b.api,'fetch',return_value=(dict(get='games',response=self.gs),'0')) as f:
        b.sync(self.path,'abc',self.day,12)
        self.assertEqual(f.call_count,1)
 @patch('bulletin.time.sleep')
 def test_empty(self,sleep):
    with patch.object(b.api,'fetch',side_effect=[self.fake('abc','games'),(dict(get='odds',response=[]),'5')]):
        note=b.sync(self.path,'abc',self.day,12,2)
        self.assertIn('1 boş',note[1])
