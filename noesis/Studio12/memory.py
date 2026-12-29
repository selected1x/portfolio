"""Offline completed-game experience; original policy weights remain unchanged."""
import argparse, hashlib, json, sqlite3
from pathlib import Path
import chess, chess.pgn, chess.engine
ROOT=Path(__file__).resolve().parent.parent
DB=ROOT/'database'/'experience_v12.sqlite'
def connect():
    DB.parent.mkdir(exist_ok=True)
    c=sqlite3.connect(DB)
    c.executescript('CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY); CREATE TABLE IF NOT EXISTS experience(game TEXT, ply INTEGER, position TEXT, move TEXT, loss INTEGER, PRIMARY KEY(game,ply)); CREATE INDEX IF NOT EXISTS pos ON experience(position);')
    return c
def key(b): return ' '.join(b.fen().split()[:4])
def rank(original,b):
    with connect() as c:
        rows=c.execute('SELECT move,COUNT(*),AVG(loss) FROM experience WHERE position=? GROUP BY move',(key(b),)).fetchall()
    quality={m:(n,loss) for m,n,loss in rows}
    # Only promote well-supported, low-loss moves among the original top three.
    top=list(original[:3]); rest=list(original[3:])
    def score(pair):
        i,m=pair; n,loss=quality.get(m.uci(),(0,9999))
        return i-(2.5 if n>=3 and loss<=35 else 0)
    return [m for _,m in sorted(enumerate(top),key=score)]+rest
def ingest(path,engine,depth):
    count=0
    with open(path,encoding='utf-8-sig',errors='replace') as f, connect() as c:
        while (g:=chess.pgn.read_game(f)) is not None:
            if g.errors or g.headers.get('Result') not in ('1-0','0-1','1/2-1/2'): continue
            moves=list(g.mainline_moves()); b=g.board()
            gid=hashlib.sha256((b.fen()+' '+ ' '.join(m.uci() for m in moves)).encode()).hexdigest()
            if c.execute('SELECT 1 FROM games WHERE id=?',(gid,)).fetchone(): continue
            rows=[]
            for ply,m in enumerate(moves):
                limit=chess.engine.Limit(depth=depth)
                best=engine.analyse(b,limit)['score'].pov(b.turn).score(mate_score=100000)
                played=engine.analyse(b,limit,root_moves=[m])['score'].pov(b.turn).score(mate_score=100000)
                rows.append((gid,ply,key(b),m.uci(),max(0,best-played))); b.push(m)
            with c:
                c.execute('INSERT INTO games VALUES (?)',(gid,)); c.executemany('INSERT INTO experience VALUES (?,?,?,?,?)',rows)
            count+=1; print(f'{path.name}: {count} yeni mac',flush=True)
    return count
def main():
    p=argparse.ArgumentParser(); p.add_argument('--depth',type=int,default=12); p.add_argument('--status',action='store_true'); a=p.parse_args()
    if a.depth<1: p.error('depth must be positive')
    inbox=ROOT/'database'/'inbox_v12'; inbox.mkdir(parents=True,exist_ok=True)
    if not a.status:
        with chess.engine.SimpleEngine.popen_uci(str(ROOT/'engines'/'stockfish.exe')) as e:
            e.configure({'Threads':1,'Hash':64})
            for path in sorted(inbox.glob('*.pgn')): ingest(path,e,a.depth)
    with connect() as c: print('Mac:',c.execute('SELECT COUNT(*) FROM games').fetchone()[0], 'Hamle:',c.execute('SELECT COUNT(*) FROM experience').fetchone()[0])
if __name__=='__main__': main()
