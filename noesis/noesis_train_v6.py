"""NOESIS 0.6 • Offline rating-specific human move ranking.
Run beside database/stream_v6.sqlite. No network and no Stockfish required.
"""
import os
for var in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
import argparse, hashlib, io, json, random, sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
import chess, chess.pgn, joblib, numpy as np, sklearn
from sklearn.feature_extraction import FeatureHasher
from sklearn.linear_model import SGDClassifier

ROOT=Path(__file__).resolve().parent
BANDS=['400-999','1000-1499','1500-1999','2000-2249','2250-2499',
       '2500-2749','2750-2999','3000-9999']
VALUES=[0,1,3,3,5,9,0]

def features(b,m):
    c=b.turn
    s,t=m.from_square,m.to_square
    x,y=(s,t) if c else (s^56,t^56)
    p=b.piece_type_at(s)
    v=1 if b.is_en_passant(m) else b.piece_type_at(t) or 0
    phase='end' if len(b.piece_map())<=12 else 'open' if b.ply()<18 else 'mid'
    cap=int(v!=0)
    check=int(b.gives_check(m))
    attacked=int(b.is_attacked_by(not c,t))
    support=int(bool(b.attackers_mask(c,t) & ~chess.BB_SQUARES[s]))
    f={f'm{x}.{y}':1,f'p{p}.{y}':1,f'from{x}':1,f'to{y}':1,
       f'{phase}.{p}.{y}':1,f'{phase}.piece{p}':1,f'pv{p}.{v}':1,
       f'risk{p}.{v}.{attacked}.{support}':1,
       'cap':cap,'check':check,'castle':int(b.is_castling(m)),
       'promotion':VALUES[m.promotion or 0]/9,'victim':VALUES[v]/9,
       'risk':-attacked*VALUES[p]/9,'supported':support,
       'center':int(y in (27,28,35,36)),'advance':(y//8-x//8)/7,
       'escape':int(b.is_attacked_by(not c,s)),
       'recapture':int(bool(b.move_stack) and b.peek().to_square==t and cap)}
    if b.move_stack:
        u=b.peek().to_square
        f[f'reply{u if c else u^56}.{p}.{y}']=1
    return f

def rank(bundle,b):
    moves=sorted(b.legal_moves,key=lambda m:m.uci())
    if not moves: return []
    X=bundle['hasher'].transform(features(b,m) for m in moves)
    scores=bundle['model'].decision_function(X)
    return [moves[i] for i in np.argsort(-scores,kind='stable')]

def snapshot(db,band):
    # Materialize one band in memory, then close before CPU-intensive processing.
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True,timeout=30)) as con:
        return con.execute("""SELECT s.id,s.color,s.player,g.pgn FROM samples s
        JOIN games g ON g.id=s.id WHERE s.band=? ORDER BY s.id,s.color""",(band,)).fetchall()

def prepare(rows,band):
    low,high=map(int,band.split('-'))
    groups=[[],[],[]]
    skipped=Counter()
    seen=set()
    for gid,color,player,text in rows:
        try:
            g=chess.pgn.read_game(io.StringIO(text))
            if not g or g.errors or g.headers.get('Result') not in ('1-0','0-1','1/2-1/2'):
                skipped['unfinished_or_invalid']+=1
                continue
            h=g.headers
            if (color not in ('White','Black') or not low<=int(h[color+'Elo'])<=high
                or h[color].lower()!=player.lower() or h['Site']!=gid
                or any(h.get(k+'Title')=='BOT' for k in ('White','Black'))
                or h.get('Variant','Standard')!='Standard' or g.board().fen()!=chess.STARTING_FEN):
                skipped['metadata']+=1
                continue
            moves=list(g.mainline_moves())
            if len(moves)<2 or any(not m for m in moves):
                skipped['short_or_null']+=1
                continue
        except (KeyError,ValueError,TypeError,IndexError):
            skipped['parse']+=1
            continue
        # Both sides, repeated games and cross-band copies share a partition.
        digest=hashlib.sha256(' '.join(m.uci() for m in moves).encode()).hexdigest()
        if (digest,color) in seen:
            skipped['duplicate_side']+=1
            continue
        seen.add((digest,color))
        bucket=int(digest[:8],16)%10
        groups[0 if bucket<8 else bucket-7].append((digest,color=='White',moves,player))
    return groups,dict(skipped)

def positions(group,stride):
    for digest,side,moves,_ in group:
        b=chess.Board()
        offset=int(digest[8:16],16)%stride
        for i,m in enumerate(moves):
            if b.turn==side and (i//2)%stride==offset:
                yield b,m
            b.push(m)

def fit(group,stride):
    rng=random.Random(42)
    group=list(group)
    rng.shuffle(group)
    hasher=FeatureHasher(n_features=65536,input_type='dict',alternate_sign=False)
    model=SGDClassifier(loss='log_loss',fit_intercept=False,learning_rate='constant',
                        eta0=.025,average=True,random_state=42)
    batch=[]
    n=0
    def update():
        # Pairwise preference: actual move versus each sampled legal alternative.
        X=hasher.transform(batch)
        diff=X[::2]-X[1::2]
        signs=np.array([rng.choice([-1,1]) for _ in range(diff.shape[0])])
        model.partial_fit(diff.multiply(signs[:,None]).tocsr(),signs,classes=[-1,1])
        batch.clear()
    for b,m in positions(group,stride):
        other=[a for a in b.legal_moves if a!=m]
        if not other: continue
        actual=features(b,m)
        for a in rng.sample(other,min(4,len(other))):
            batch.extend((actual,features(b,a)))
        n+=1
        if len(batch)>=4096: update()
        if n%10000==0: print('  Eğitim konumu',n,flush=True)
    if batch: update()
    if not n: raise ValueError('Eğitim için seçimli konum yok')
    return dict(model=model,hasher=hasher,train_positions=n)

def evaluate(bundle,group,stride):
    total=one=three=forced=0
    random_one=random_three=0.
    for b,m in positions(group,stride):
        order=rank(bundle,b)
        if len(order)==1:
            forced+=1
            continue
        total+=1
        one+=order[0]==m
        three+=m in order[:3]
        random_one+=1/len(order)
        random_three+=min(3,len(order))/len(order)
    def ratio(x): return x/total if total else None
    return dict(positions=total,forced_excluded=forced,top1=ratio(one),top3=ratio(three),
                random_top1=ratio(random_one),random_top3=ratio(random_three))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=ROOT/'database'/'stream_v6.sqlite')
    p.add_argument('--bands',nargs='+',choices=BANDS,default=BANDS)
    p.add_argument('--min-samples',type=int,default=5000,help='Raw selected sides before cleaning')
    p.add_argument('--stride',type=int,default=1,help='Sample every Nth turn of the selected player')
    p.add_argument('--stats',action='store_true')
    p.add_argument('--out',type=Path,default=ROOT/'models'/'v6')
    p.add_argument('--retrain',action='store_true')
    a=p.parse_args()
    if min(a.min_samples,a.stride)<1 or not a.db.is_file():
        p.error('Veritabanı yolunu ve pozitif sınırları kontrol et: '+str(a.db))
    for band in dict.fromkeys(a.bands):
        rows=snapshot(a.db,band)
        print(band,len(rows),'örnek,',len({r[2] for r in rows}),'oyuncu',flush=True)
        if a.stats: continue
        if len(rows)<a.min_samples:
            print('  Kota bekleniyor')
            continue
        folder=a.out/('stride_'+str(a.stride))
        dest=folder/('noesis_'+band+'.joblib')
        report=dest.with_suffix('.json')
        if dest.exists() and report.exists() and not a.retrain:
            print('  Kayıtlı model korunuyor')
            continue
        groups,skipped=prepare(rows,band)
        train,val,test=groups
        sizes=[len(x) for x in groups]
        print('  Eğitim / doğrulama / test (oyuncu-maç)',sizes,'Elenen',skipped,flush=True)
        if not all(sizes):
            print('  Bölümlerden biri boş, model kaydedilmedi')
            continue
        bundle=fit(train,a.stride)
        metrics=dict(band=band,raw_samples=len(rows),stride=a.stride,split_sizes=sizes,
                     skipped=skipped,train_positions=bundle['train_positions'],
                     sklearn=sklearn.__version__,chess=chess.__version__,version='0.6',
                     test_players_seen_in_train=len({r[3] for r in train}&{r[3] for r in test}))
        for name,part in [('validation',val),('test',test)]:
            metrics[name]=evaluate(bundle,part,a.stride)
            print(' ',name,metrics[name],flush=True)
        folder.mkdir(parents=True,exist_ok=True)
        bundle['metrics']=metrics
        temp=dest.with_suffix('.joblib.tmp')
        joblib.dump(bundle,temp,compress=3)
        temp.replace(dest)
        temp=report.with_suffix('.json.tmp')
        temp.write_text(json.dumps(metrics,indent=2),encoding='utf8')
        temp.replace(report)
        print('  Kaydedildi',dest,flush=True)

if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: print('Durduruldu. Tamamlanan modeller korundu.')
