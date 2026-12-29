"""Local NOESIS v6 policy tournament. Only load trusted, locally trained models."""
import argparse, datetime, itertools, json
from collections import Counter
from pathlib import Path
import noesis_train_v6 as train
import chess, chess.pgn, joblib

ROOT = Path(__file__).resolve().parent
LINES = ['', 'e4 e5 Nf3 Nc6 Bc4 Bc5', 'e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6',
         'd4 d5 c4 e6', 'e4 e6 d4 d5', 'e4 c6 d4 d5', 'd4 Nf6 c4 g6 Nc3 Bg7',
         'c4 e5 Nc3 Nf6', 'Nf3 d5 g3 Nf6', 'd4 d5 c4 c6']

import chess.engine


def mate(b):
    for m in b.legal_moves:
        if b.gives_check(m):
            b.push(m)
            won=b.is_checkmate()
            b.pop()
            if won: return m
    return None

def choose(b, ranked, engine, depth, stats):
    win=mate(b)
    if win:
        stats['mate_override']+=int(win!=ranked[0])
        return win
    candidate=ranked[0]
    for m in ranked:
        b.push(m)
        danger=mate(b) is not None if not b.is_game_over() else False
        b.pop()
        if not danger:
            candidate=m
            break
    stats['mate_defense']+=int(candidate!=ranked[0])
    b.push(candidate)
    repeated=b.is_repetition(2)
    b.pop()
    claim=b.can_claim_draw()
    if not claim and not repeated: return candidate
    # Keep the human preference unless it repeats or a draw is available.
    moves=[]
    for m in ranked:
        b.push(m)
        safe=not b.is_repetition(2) and not b.is_game_over(claim_draw=True) and mate(b) is None
        b.pop()
        if safe: moves.append(m)
    if moves:
        info=engine.analyse(b,chess.engine.Limit(depth=depth),root_moves=moves)
        cp=info['score'].pov(b.turn).score(mate_score=100000)
        if cp>=80:
            stats['sf_repeat_decision']+=1
            return info['pv'][0]
    if claim:
        stats['claims']+=1
        return None
    return candidate

def play(models, white, black, line, engine, depth, stats):
    board=chess.Board()
    for san in line.split():
        board.push_san(san)
    while True:
        outcome=board.outcome(claim_draw=False)
        if outcome:
            break
        player=white if board.turn else black
        m=choose(board,train.rank(models[player],board),engine,depth,stats)
        if m is None:
            outcome=board.outcome(claim_draw=True)
            break
        board.push(m)
    game=chess.pgn.Game.from_board(board)
    game.headers.update(Event='NOESIS Arena v9',White=white,Black=black,
                        Result=outcome.result(),EndReason=outcome.termination.name,
                        BookPlies=str(len(line.split())))
    return game,outcome

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bands',nargs='+',choices=train.BANDS)
    parser.add_argument('--openings',type=int,choices=range(1,len(LINES)+1),default=10)
    parser.add_argument('--engine',default=str(ROOT/'engines'/'stockfish.exe'))
    parser.add_argument('--depth',type=int,default=10)
    args=parser.parse_args()
    if args.depth<1: parser.error('depth must be positive')
    stats=Counter()
    models={}
    for name in args.bands or train.BANDS:
        path=ROOT/'models'/'v6'/'stride_1'/f'noesis_{name}.joblib'
        if not path.exists() and not args.bands: continue
        if not path.is_file(): parser.error(str(path))
        model=joblib.load(path)
        if model['metrics']['band']!=name or model['metrics']['version']!='0.6':
            parser.error('Model uyuşmuyor '+name)
        models[name]=model
    n=len(models)
    if n<2: parser.error('En az iki v6 modeli gerekli')
    folder=ROOT/'benchmarks'/datetime.datetime.now().strftime('arena_v9_%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True)
    table={name:dict(W=0,D=0,L=0,points=0.) for name in models}
    reasons=Counter()
    expected=n*(n-1)*args.openings
    print('Rapor klasörü',folder,flush=True)
    i=0
    with chess.engine.SimpleEngine.popen_uci(args.engine) as engine, (folder/'games.pgn').open('w',encoding='utf8') as out:
        for line in LINES[:args.openings]:
            for a,b in itertools.combinations(models,2):
                for white,black in [(a,b),(b,a)]:
                    game,end=play(models,white,black,line,engine,args.depth,stats)
                    i+=1
                    game.headers['Round']=str(i)
                    print(game,end='\n\n',file=out,flush=True)
                    reasons[end.termination.name]+=1
                    for name,color in [(white,True),(black,False)]:
                        key='D' if end.winner is None else 'W' if end.winner==color else 'L'
                        table[name][key]+=1
                        table[name]['points']+={'D':.5,'W':1,'L':0}[key]
                    print(f'{i}/{expected}',white,black,end.result(),end.termination.name,flush=True)
                    data=dict(completed=i,expected=expected,standings=table,terminations=reasons,actions=stats,engine=engine.id,depth=args.depth)
                    tmp=folder/'score.tmp'
                    tmp.write_text(json.dumps(data,indent=2),encoding='utf8')
                    tmp.replace(folder/'score.json')
    print(dict(stats))
    for name,row in sorted(table.items(),key=lambda x:-x[1]['points']):
        print(name,row)
    print('Rapor klasörü',folder)

if __name__=='__main__': main()
