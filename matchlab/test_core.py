import unittest,tempfile
from pathlib import Path
from sports_core import *
class CoreTest(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"test.sqlite"
            base=dict(sport="basketball",league="TEST",home="A",away="B",source="TEST",bookmaker="TEST",phase="closing",scope="full_game",home_odds=1.6,away_odds=2.5,total_line=200.5,over_odds=1.9,under_odds=1.9,home_handicap=-4.5,home_spread_odds=1.9,away_spread_odds=1.9)
            past=dict(base,start="2026-11-01T18:00:00+00:00",home_score=110,away_score=95)
            dup=dict(past,snapshot="2026-11-01T17:00:00+00:00")
            future=dict(past,start="2026-12-22T18:00:00+00:00")
            bad=dict(past,snapshot="2026-11-01T19:00:00+00:00")
            target=dict(base,start="2026-12-21T18:00:00+00:00")
            n,err=import_rows(pd.DataFrame([past,dup,future,bad,target]),path=db)
            self.assertEqual(n,4);self.assertEqual(len(err),1)
            df=load(db);t=df[df.home_score.isna()].iloc[0]
            for m in ["winner","total","spread"]:
                p=profile(df,t,m)
                self.assertEqual(len(p),1)
                self.assertEqual(list(outcomes(p,t,m).values()),[1,0,0])
            self.assertEqual(len(form(completed(df,t),"A")),1)
            self.assertEqual(import_rows(pd.DataFrame([past]),path=db)[0],1)
            self.assertEqual(len(load(db)),4)
    def test_invalid_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            n,e=import_rows(pd.DataFrame([dict(sport="basketball",league="L",start="2026-01-01",home="A",away="B",source="S",scope="full_game",bookmaker="B",home_odds=1)]),path=Path(tmp)/"a.sqlite")
            self.assertEqual(n,0);self.assertEqual(len(e),1)
if __name__=="__main__":unittest.main()
