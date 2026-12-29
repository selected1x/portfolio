from pathlib import Path
import pandas as pd
import streamlit as st
NAMES=dict(zip('HOU OKC GS LAL CLE NY DAL SA BKN CHA MIA ORL ATL TOR BOS PHI CHI DET MEM NO MIL WSH LAC UTAH PHX SAC MIN POR IND DEN'.split(),'Houston Rockets|Oklahoma City Thunder|Golden State Warriors|Los Angeles Lakers|Cleveland Cavaliers|New York Knicks|Dallas Mavericks|San Antonio Spurs|Brooklyn Nets|Charlotte Hornets|Miami Heat|Orlando Magic|Atlanta Hawks|Toronto Raptors|Boston Celtics|Philadelphia 76ers|Chicago Bulls|Detroit Pistons|Memphis Grizzlies|New Orleans Pelicans|Milwaukee Bucks|Washington Wizards|Los Angeles Clippers|Utah Jazz|Phoenix Suns|Sacramento Kings|Minnesota Timberwolves|Portland Trail Blazers|Indiana Pacers|Denver Nuggets'.split('|')))
CREDIT='2025–26 · ESPN / SportsDataverse hoopR · [nba-season-data](https://github.com/ismayc/nba-season-data) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)'
@st.cache_data(show_spinner=False)
def load26():
    d=pd.read_csv(Path(__file__).with_name('box_scores.csv'))
    d=d[~d.did_not_play & d.player_id.notna() & d.player.notna()].sort_values('game_date').copy()
    d['EFF']=d.pts+d.trb+d.ast+d.stl+d.blk-d.tov-(d.fga-d.fgm)-(d.fta-d.ftm)
    d['TSA']=d.fga+.44*d.fta
    return d
def summary(d):
    a=d.groupby(['player_id','player'],as_index=False).agg(Maç=('game_id','nunique'),Dakika=('minutes','mean'),Sayı=('pts','mean'),Ribaund=('trb','mean'),Asist=('ast','mean'),Blok=('blk','mean'),Çalma=('stl','mean'),Kayıp=('tov','mean'),EFF=('EFF','mean'),attempt=('TSA','mean'))
    a['TS %']=50*a.Sayı/a.attempt.where(a.attempt>0)
    return a.drop(columns='attempt').sort_values('EFF',ascending=False).rename(columns={'player':'Oyuncu'})
def games(d):
    t=d.groupby(['game_id','game_date','home_away','team','opponent'],as_index=False).pts.sum()
    return t.merge(t[['game_id','team','pts']].rename(columns={'team':'opponent','pts':'against'}),on=['game_id','opponent'],validate='one_to_one')
def view(v=None):
    d=load26()
    st.subheader('NBA · 2025–26 arşivi')
    st.caption(CREDIT)
    opts=sorted(NAMES,key=NAMES.get)
    if v is not None:
        both=[i for i in opts if NAMES[i] in (v.home,v.away)]
        if both:opts=both
        st.caption('Önceki sezon kadroları gösterilir. Güncel oyuncular için Oyuncular sekmesini kullan.')
    for col,name,x in zip(st.columns(3),['Maç','Takım','Oynayan oyuncu'],[d.game_id.nunique(),d.team.nunique(),d.player_id.nunique()]):col.metric(name,x)
    a,b,c=st.columns(3)
    tm=a.selectbox('Arşiv takımı',opts,format_func=NAMES.get)
    stage=b.selectbox('Aşama',['Tümü','Normal sezon','Play-In','Playoff'])
    site=c.selectbox('Saha filtresi',['Tümü','İç saha','Deplasman'])
    if stage!='Tümü':d=d[d.season_type=={'Normal sezon':'Regular Season','Play-In':'Play-In','Playoff':'Playoffs'}[stage]]
    t=games(d)
    if site!='Tümü':
        loc='home' if site=='İç saha' else 'away'
        t=t[t.home_away==loc];d=d[d.home_away==loc]
    z=d[d.team==tm]
    t=t[t.team==tm].sort_values('game_date',ascending=False)
    if z.empty:st.info('Bu seçimde maç yok. Aşamayı veya saha filtresini değiştir.');return
    st.write(f'{NAMES[tm]} · {len(t)} maç · {t.pts.mean():.1f} sayı attı · {t.against.mean():.1f} sayı yedi')
    a=summary(z)
    st.dataframe(a.drop(columns='player_id').round(2),hide_index=True)
    st.caption('Maç başı ortalamalar. TS % toplam atış ve sayı üzerinden hesaplanır. Süresi eksik kayıtlar dakika ortalamasına girmez.')
    ids=dict(zip(a.player_id,a.Oyuncu))
    pid=st.selectbox('Oyuncu geçmişi',list(ids),format_func=ids.get)
    p=z[z.player_id==pid].copy()
    p['Önceki 5 EFF']=p.EFF.shift(1).rolling(5).mean()
    err=(p.EFF-p['Önceki 5 EFF']).abs().dropna()
    if len(err):st.write(f'Önceki beş maçın EFF ortalaması, takip eden {len(err)} maçta gerçek değerden ortalama {err.mean():.2f} puan saptı.')
    else:st.caption('Verimlilik testi için altı maç gerekiyor.')
    st.line_chart(p.set_index('game_date')[['EFF','Önceki 5 EFF']])
    log=p[['game_date','opponent','minutes','pts','trb','ast','stl','blk','tov','EFF','Önceki 5 EFF']].iloc[::-1].round(2)
    log.columns=['Tarih','Rakip','Dakika','Sayı','Ribaund','Asist','Çalma','Blok','Kayıp','EFF','Önceki 5 EFF']
    st.dataframe(log,hide_index=True)
    st.download_button('Oyuncu geçmişini indir',log.to_csv(index=False).encode('utf-8-sig'),f'{tm}_{int(pid)}.csv')
    with st.expander('Takım maçları'):
        st.caption('Skorlar, kimliği bulunan oyuncuların sayıları toplanarak türetildi. Tarihler kaynak dosyadaki maç günleridir.')
        x=t[['game_date','opponent','pts','against']].copy()
        x.columns=['Tarih','Rakip','Attı','Yedi'];st.dataframe(x,hide_index=True)
