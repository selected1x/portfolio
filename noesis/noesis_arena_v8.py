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

def play(models, white, black, line):
    board=chess.Board()
    for san in line.split():
        board.push_san(san)
    while True:
        outcome=board.outcome(claim_draw=True)
        if outcome:
            break
        player=white if board.turn else black
        board.push(train.rank(models[player],board)[0])
    game=chess.pgn.Game.from_board(board)
    game.headers.update(Event='NOESIS Local Arena',White=white,Black=black,
                        Result=outcome.result(),EndReason=outcome.termination.name,
                        BookPlies=str(len(line.split())))
    return game,outcome

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bands',nargs='+',choices=train.BANDS)
    parser.add_argument('--openings',type=int,choices=range(1,len(LINES)+1),default=10)
    args=parser.parse_args()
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
    folder=ROOT/'benchmarks'/datetime.datetime.now().strftime('arena_%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True)
    table={name:dict(W=0,D=0,L=0,points=0.) for name in models}
    reasons=Counter()
    expected=n*(n-1)*args.openings
    print('Rapor klasörü',folder,flush=True)
    i=0
    with (folder/'games.pgn').open('w',encoding='utf8') as out:
        for line in LINES[:args.openings]:
            for a,b in itertools.combinations(models,2):
                for white,black in [(a,b),(b,a)]:
                    game,end=play(models,white,black,line)
                    i+=1
                    game.headers['Round']=str(i)
                    print(game,end='\n\n',file=out,flush=True)
                    reasons[end.termination.name]+=1
                    for name,color in [(white,True),(black,False)]:
                        key='D' if end.winner is None else 'W' if end.winner==color else 'L'
                        table[name][key]+=1
                        table[name]['points']+={'D':.5,'W':1,'L':0}[key]
                    print(f'{i}/{expected}',white,black,end.result(),end.termination.name,flush=True)
                    data=dict(completed=i,expected=expected,standings=table,terminations=reasons)
                    tmp=folder/'score.tmp'
                    tmp.write_text(json.dumps(data,indent=2),encoding='utf8')
                    tmp.replace(folder/'score.json')
    for name,row in sorted(table.items(),key=lambda x:-x[1]['points']):
        print(name,row)
    print('Rapor klasörü',folder)

if __name__=='__main__': main()
