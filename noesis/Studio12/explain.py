import chess, chess.engine
from collections import Counter
import noesis_train_v6 as train
import noesis_arena_v9 as arena

pieces=['','piyon','at','fil','kale','vezir','şah']
def square(s): return chess.square_name(s)
def factors(b,model,r):
    if len(r)<2: return []
    def group(k):
        if k.startswith(('open.', 'mid.', 'end.')):return 'Oyun evresi ve taş seçimi'
        if k.startswith('reply'):return 'Rakibin son hamlesine yanıt'
        if k.startswith(('risk','supported','escape')):return 'Tehdit ve savunma'
        if k.startswith(('cap','victim','pv','recapture')):return 'Taş değişimi'
        return {'check':'Şah çekme','castle':'Rok','advance':'İlerleme','center':'Merkeze yerleşme','promotion':'Terfi'}.get(k,'Taş ve kare tercihleri')
    d=Counter()
    for sign,m in zip([1,-1],r):
        for k,v in train.features(b,m).items():
            if v:d[group(k)]+=sign*float(model['model'].coef_[0,model['hasher'].transform([{k:v}]).indices[0]])*v
    return sorted([[k,round(v,4)] for k,v in d.items() if abs(v)>.00005],key=lambda z:-abs(z[1]))

class Probe:
    def __init__(self,path):
        self.path=path
        self.text=''
    def analyse(self,b,limit,root_moves):
        with chess.engine.SimpleEngine.popen_uci(str(self.path)) as e:
            info=e.analyse(b,limit,root_moves=root_moves)
            v=info['score'].pov(b.turn)
            score=f'{v.score()/100:+.2f} piyon' if not v.is_mate() else str(v)
            self.text=f"Stockfish · d{info['depth']} · {len(root_moves)} alternatif arasında {b.san(info['pv'][0])} ({score}, oynayan taraf)."
            return info

def watch(b,model,hybrid,path):
    if b.is_game_over(): raise ValueError('Maç tamamlandı')
    r=train.rank(model,b)
    top=[b.san(m) for m in r[:3]]
    stats=Counter()
    probe=Probe(path)
    m=arena.choose(b,r,probe,10,stats) if hybrid else r[0]
    if m is None:return dict(draw=True,engine=probe.text)
    msg=[]
    if stats['mate_override']:msg.append('Mat kontrolü ilk tercihi değiştirdi.')
    if stats['mate_defense']:
        b.push(r[0]); threat=arena.mate(b)
        if threat:msg.append(f'{top[0]} oynansaydı rakip {b.san(threat)} ile mat edebilirdi.')
        b.pop()
    if stats['sf_repeat_decision']:msg.append('Tekrarı önlemek için Stockfish’in değerlendirdiği alternatif seçildi.')
    if not msg:msg.append('Tek yasal hamle.' if len(r)==1 else 'Modelin ilk tercihi oynandı.')
    p=pieces[b.piece_type_at(m.from_square)]
    a,t=square(m.from_square),square(m.to_square)
    facts=[]
    if b.is_castling(m):facts.append('Kısa rok yapıldı.' if b.is_kingside_castling(m) else 'Uzun rok yapıldı.')
    if b.is_capture(m):facts.append('Rakibin '+('piyon' if b.is_en_passant(m) else pieces[b.piece_type_at(m.to_square)])+' taşı alındı.')
    if m.promotion:facts.append('Terfi → '+pieces[m.promotion]+'.')
    if t in ('d4','d5','e4','e5'):facts.append('Taş merkezdeki dört kareden birine yerleşti.')
    if b.is_check():facts.append('Şah tehdidi giderildi.')
    after=b.copy()
    after.push(m)
    if after.is_checkmate():facts.append('Şah mat.')
    elif after.is_check():facts.append('Rakip şah tehdit altında.')
    if after.is_repetition(2):facts.append('Bu konum daha önce de oluştu.')
    if not facts:
        targets=[square(x) for x in sorted(after.attacks(m.to_square)) if after.color_at(x)==after.turn]
        if targets:facts.append('Taşın saldırdığı rakip taşların kareleri: '+', '.join(targets)+'.')
        else:facts.append(f'{t} karesini savunan diğer taş sayısı: {len(after.attackers(b.turn,m.to_square))}.')
    return dict(move=m.uci(),san=b.san(m),label=f'{p.capitalize()} · {a} → {t}',why=' '.join(msg),facts=' '.join(facts),
                top=top,features=factors(b,model,r),engine=probe.text)
