"""NOESIS Studio • local only. Load only your own trained joblib files."""
import json, io, sys, webbrowser, secrets, threading, os
from collections import Counter
from functools import lru_cache
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=next((d for d in (HERE,*HERE.parents) if (d/'noesis_train_v6.py').exists()),Path.home()/'NOESIS')
sys.path.insert(0,str(ROOT))
import noesis_train_v6 as train
import noesis_arena_v9 as arena
import chess, chess.engine, chess.pgn, chess.svg, joblib
SF=ROOT/'engines'/'stockfish.exe'
models={b:ROOT/'models'/'v6'/'stride_1'/f'noesis_{b}.joblib' for b in train.BANDS}
models={k:p for k,p in models.items() if p.exists()}
games=(HERE/'NOESIS_300.pgn').read_text(encoding='utf8').strip().split('\n\n[Event ')
games=[s if i==0 else '[Event '+s for i,s in enumerate(games)]
@lru_cache(None)
def model(name):
    return joblib.load(models[name])
@lru_cache(12)
def archive(i):
    g=chess.pgn.read_game(io.StringIO(games[i]))
    return dict(title=f"{g.headers['White']} – {g.headers['Black']}   ·   {g.headers['Result']}",
                moves=[n.move.uci() for n in g.mainline()],
                notes={j:' '.join(getattr(n,'comments',[]) or [getattr(n,'comment','')]) for j,n in enumerate(g.mainline(),1)})
def run(q):
    op=q.get('op')
    if op=='start':return dict(models=list(models),sf=SF.exists(),games=len(games))
    if op=='archive':return archive(int(q['i']))
    b=chess.Board()
    for u in q['moves']:
        m=b.parse_uci(u)
        if not m: raise ValueError('Boş hamle')
        b.push(m)
    if op=='watch':
        from explain import watch
        return watch(b,model(q['name']),q['hybrid'],SF)
    if op=='compare':
        if b.is_game_over():return {}
        return {k:[b.san(m) for m in train.rank(model(k),b)[:3]] for k in models}
    if op=='reply' and not b.is_game_over():
        ranked=train.rank(model(q['name']),b)
        if os.environ.get("NOESIS_MEMORY")=="1":
            from memory import rank
            ranked=rank(ranked,b)
        chosen=ranked[0]
        info='Modelin ilk tercihi'
        if q['hybrid']:
            stats=Counter()
            with chess.engine.SimpleEngine.popen_uci(str(SF)) as eng:
                chosen=arena.choose(b,ranked,eng,10,stats)
            if chosen is None:return dict(draw=True)
            if stats['sf_repeat_decision']:info='Stockfish · tekrar kontrolü'
            elif stats['mate_override']:info='Tek hamlede mat'
            elif stats['mate_defense']:info='Mat savunması'
        return dict(move=chosen.uci(),info=info+' · '+b.san(chosen),first=b.san(ranked[0]))
    result=b.outcome(claim_draw=q.get('claim',False))
    if op=='save':
        g=chess.pgn.Game.from_board(b)
        g.headers.update(White=q['white'],Black=q['black'],Event='NOESIS Studio',Result=result.result() if result else '*')
        return dict(pgn=str(g))
    flip=q.get('flip',False)
    image=chess.svg.board(b,orientation=not flip,coordinates=(op=='watchboard'),lastmove=b.peek() if b.move_stack else None,
        check=b.king(b.turn) if b.is_check() else None,colors={'square light':'#f1dfbb','square dark':'#779384',
        'square dark lastmove':'#c1ac56','square light lastmove':'#efd777'})
    return dict(svg=image,legal=[m.uci() for m in b.legal_moves],turn=b.turn,check=b.is_check(),
        result=result.result() if result else '',reason=result.termination.name if result else '',
        canClaim=b.can_claim_draw(),san=b.root().variation_san(b.move_stack),fen=b.fen())
token=secrets.token_hex(24)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,typ='application/json',status=200):
        data=data.encode()
        self.send_response(status)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path not in ['/', '/play'] or self.headers.get('Host')!=host:return self.send_error(404)
        self.send((HERE/('watch.html' if self.path=='/' else 'studio.html')).read_text(encoding='utf8').replace('TOKENHERE',token),'text/html')
    def do_POST(self):
        if self.headers.get('Host')!=host or self.headers.get('X-Local')!=token:return self.send_error(403)
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<50000:raise ValueError('İstek çok büyük')
            answer=run(json.loads(self.rfile.read(size)))
            self.send(json.dumps(answer))
        except Exception as e:self.send(json.dumps(dict(error=str(e))),status=400)
if __name__=='__main__':
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        print('http://'+host,flush=True)
        if '--no-browser' not in sys.argv: threading.Timer(.4,webbrowser.open,args=('http://'+host,)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass
