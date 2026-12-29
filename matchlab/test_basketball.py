import unittest,tempfile,copy
from pathlib import Path
from api_sports_basketball import *
from sports_core import load
class BasketTest(unittest.TestCase):
    def test_parser(self):
        self.assertEqual(parse_dashboard('Response | GET : URL\n{\nget: "games"\nerrors: []\nresults: 0\nresponse: []\n}')["response"],[])
    def test_status_and_projection(self):
        x={"id":1,"date":"2026-12-21T20:00:00+00:00","league":{"id":12,"name":"NBA","season":"2026-2027"},"country":{"name":"USA"},"teams":{"home":{"id":1,"name":"A"},"away":{"id":2,"name":"B"}},"status":{"short":"NS"},"scores":{"home":{},"away":{}}}
        def payload(*records):return dict(get="games",errors=[],results=len(records),response=list(records))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.sqlite"
            upsert_games(payload(x),p)
            self.assertEqual(len(load(p)),1)
            final=copy.deepcopy(x);final["status"]["short"]="AOT"
            final["scores"]={"home":dict(quarter_1=20,quarter_2=20,quarter_3=20,quarter_4=20,over_time=10,total=90),"away":dict(quarter_1=20,quarter_2=20,quarter_3=20,quarter_4=20,over_time=8,total=88)}
            upsert_games(payload(final),p);upsert_games(payload(x),p)
            self.assertEqual(len(games(p)),1)
            frame=load(p)
            self.assertEqual(len(frame),7)
            self.assertEqual(frame[frame.scope=="regulation"].home_score.iloc[0],80)
            self.assertEqual(frame[frame.scope=="full_game"].home_score.iloc[0],90)
            cancel=copy.deepcopy(x);cancel["id"]=2;cancel["status"]["short"]="CANC"
            upsert_games(payload(cancel),p);self.assertEqual(len(games(p)),2);self.assertEqual(len(load(p)),7)
    def test_raw_odds(self):
        pld={"get":"odds","errors":[],"results":1,"response":[{"game":{"id":3},"bookmakers":[{"name":"Book","bets":[{"id":1,"name":"Example","values":[{"value":"Home","odd":"1.75"}]}]}]}]}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.sqlite";self.assertEqual(store_odds(pld,p),1)
            self.assertEqual(len(odds_table(raw_odds(p,3))),1)
if __name__=="__main__":unittest.main()
