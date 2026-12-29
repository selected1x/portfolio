import argparse,random,chess,chess.engine,numpy as np
from pathlib import Path
from sklearn.feature_extraction import FeatureHasher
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

import zipfile,io
def rank_chat(path,b,band):
    if band not in BANDS:raise ValueError(band)
    with zipfile.ZipFile(path) as z:
        name=band+'.npy'
        if z.getinfo(name).file_size>530000:raise ValueError(name)
        w=np.load(io.BytesIO(z.read(name)),allow_pickle=False)
        assert w.shape==(65536,) and w.dtype==np.float64 and np.isfinite(w).all()
    moves=sorted(b.legal_moves,key=lambda m:m.uci())
    if not moves:return []
    h=FeatureHasher(n_features=65536,input_type='dict',alternate_sign=False)
    scores=h.transform(features(b,m) for m in moves)@w
    return [moves[i] for i in np.argsort(-scores,kind='stable')]

ROOT=Path(__file__).resolve().parent
GAMES=[
'd4 d6 Nf3 Nc6 e4 d5 exd5 Qxd5 Nc3 Qe6+ Be2 Nh6 d5 Qd6 Nb5 Qb4+ Bd2 Qc5 Nxc7+ Kd8 Nxa8 Ng4 O-O Qd6 dxc6',
'd4 d5 Bf4 e6 e3 h6 Nf3 Bd6 Ne5 Bxe5 Bxe5 Nf6 Bd3 Rg8 Nd2 Ng4 Qxg4 g5 O-O f5 Qh5+ Rg6 Qxg6+ Ke7 Qxh6 Qg8 Qxg5+ Kf7 Qf6+ Ke8 Bxc7 Qg4 Bd6 f4']
PROFILES={'socrates':(0.6,0.03),'prometheus':(1,0.12),'dionysus':(1.5,0.27)}

def mates(b):
    for m in list(b.legal_moves):
        if b.gives_check(m):
            b.push(m)
            won=b.is_checkmate()
            b.pop()
            if won:return m

def inspect_position(b,e,args,rng):
    rank=rank_chat(ROOT/'NOESIS_CHAT.zip',b,args.band)
    raw=rank[0]
    win=mates(b)
    bad={}
    safe=[]
    for m in rank:
        b.push(m)
        reply=None if b.is_game_over() else mates(b)
        if reply:bad[m]=b.san(reply)
        else:safe.append(m)
        b.pop()
        if len(safe)>=3:break
    limit=chess.engine.Limit(depth=args.depth)
    sf=e.analyse(b,limit,game=object())['pv'][0]
    options=list(dict.fromkeys([sf,raw]+safe+([win] if win else [])))
    lines=e.analyse(b,limit,root_moves=options,multipv=len(options),game=object())
    scores={i['pv'][0]:i['score'].pov(b.turn) for i in lines}
    best=max(scores,key=scores.get)
    level=BANDS.index(args.band)
    factor,prob=PROFILES[args.profile]
    cap=int([260,190,135,90,65,45][level]*factor)
    def acceptable(m):
        if scores[best].is_mate() or scores[m].is_mate():return scores[m]==scores[best]
        return scores[best].score()-scores[m].score()<=cap
    pool=[m for m in safe if acceptable(m)]
    if win:chosen,why=win,'Tek hamlede mat'
    elif not safe:chosen,why=best,'Mat kaçınılmaz'
    elif not pool:chosen,why=best,'Kayıp sınırı'
    elif len(pool)>1 and rng.random()<prob*(1-level/8):
        chosen,why=rng.choice(pool[1:]),'Profil varyasyonu'
    else:chosen,why=pool[0],'Model sırası' if pool[0]==raw else 'Güvenli alternatif'
    if raw in bad:why+=' / ham yanıta karşı '+bad[raw]
    def show(m):
        s=scores[m]
        return b.san(m)+' '+(str(s) if s.is_mate() else f'{s.score()/100:+.2f}')
    print(b.fullmove_number, 'Beyaz' if b.turn else 'Siyah', '| Ham',show(raw),'| v12',show(chosen),'| SF',show(best),'|',why,flush=True)
    return chosen

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--engine',default=str(ROOT.parent/'engines'/'stockfish.exe'))
    p.add_argument('--band',choices=BANDS[:6],default=BANDS[5])
    p.add_argument('--profile',choices=PROFILES,default='prometheus')
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--depth',type=int,default=16)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--fen')
    group.add_argument('--moves')
    group.add_argument('--replay',action='store_true')
    args=p.parse_args()
    if args.depth<1:p.error('Derinlik pozitif olmalı')
    rng=random.Random(args.seed)
    with chess.engine.SimpleEngine.popen_uci(args.engine) as e:
        print(e.id['name'],args.depth,args.band,args.profile,args.seed)
        if args.replay:
            b=chess.Board()
            for san in GAMES[0].split():
                if b.turn:inspect_position(b,e,args,rng)
                b.push_san(san)
            return
        if args.moves is not None or args.fen:
            b=chess.Board(args.fen or chess.STARTING_FEN)
            for san in (args.moves or '').split():b.push_san(san)
            if not b.is_valid() or b.is_game_over():p.error('Geçersiz veya bitmiş konum')
            inspect_position(b,e,args,rng)
            return
        for game,end in zip(GAMES,[22,34]):
            b=chess.Board()
            for san in game.split()[:end]:b.push_san(san)
            old=b.fen()
            m=inspect_position(b,e,args,rng)
            assert old==b.fen()
            b.push(m)
            if end==22:assert not mates(b)
            else:assert b.is_checkmate()
        print('İki taktik testi geçti.')
if __name__=='__main__':main()
