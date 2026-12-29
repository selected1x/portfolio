import streamlit as st
import pandas as pd
import plotly.express as px
import living_ui as living
import momentum as mo
import connected as cn
import ultimate12 as u
from datetime import datetime
from zoneinfo import ZoneInfo
from bulletin import fixtures
from sports_core import DB
CSS='''<style>.stApp{font-family:system-ui,sans-serif} .block-container{max-width:1350px;padding-top:2rem} [data-testid=stMetric]{border:1px solid #78838b44;border-radius:12px;padding:15px} [data-testid=stSidebar] h2{font-size:1rem} .mlhero{padding:30px;border-left:4px solid #d99b57;background:#78838b14;border-radius:10px;margin-bottom:20px}.mlhero h1{margin:0;font-size:2.5rem}.mlhero p{opacity:.8}</style>'''
def go(p):cn.go(p)

def dashboard():
    st.markdown('<div class="mlhero"><small>MATCHLAB / BASKETBOL DERGİSİ</small><h1>Oyunun ötesine geç.</h1><p>Takip et · Keşfet · Öğren</p></div>',unsafe_allow_html=True)
    d=living.get(); a,b,c=st.columns(3);a.metric('Oyuncu',d.player_id.nunique());b.metric('Oyuncu-maç',len(d));c.metric('Arşiv sonu',str(d.date.max().date()))
    import leaders_ui
    leaders_ui.showcase(d)
    st.subheader('Günün maçları')
    try:
        g=fixtures(DB,datetime.now(ZoneInfo("Europe/Istanbul")).date(),12)
        if g.empty:st.info('Bugün için yerel fikstür yok. Maç merkezinden güncelleyebilirsin.')
        else:
            for i,r in enumerate(g.itertuples()):
                with st.container(border=True):
                    st.write(f'{r.home} — {r.away}');st.caption(f'{r.tr:%H:%M} · {r.status}');st.button('Maçı incele',key=f'frontgame{i}',on_click=select_game,args=(r.game_id,))
    except Exception as e:st.info(f'Yerel fikstür okunamadı: {e}')
    st.button('Maç merkezine git',on_click=go,args=('Basketbol bülteni',))
    st.subheader('Form radarında');st.caption('Tarihsel örnek · canlı form değil')
    cut=d.date.max(); rr=living.results((living.ROOT/'box_scores.csv').stat().st_mtime_ns,cut.date(),5,20,15);rr=[r for r in rr if (cut-r['date']).days<=30]
    for col,r in zip(st.columns(3),sorted(rr,key=lambda x:x['score'],reverse=True)[:3]):
        with col:
            st.metric(r['player'],f"{r['score']:+.1f}",r['state']);st.line_chart(r['trend'],height=100);st.button('Profili aç',key='front'+str(r['player_id']),on_click=select_player,args=(r['player_id'],))
    st.button('Tüm form radarını aç',on_click=go,args=('Momentum duvarı',))
    st.subheader('Günün keşfi');story(d,compact=True)
    st.subheader('Bugün ne öğrenelim?');st.write('Pick and roll: bir perde nasıl avantaj yaratır?');st.button('Animasyonlu dersi aç',on_click=go,args=('Taktik laboratuvarı',))
def select_player(pid):cn.entity('player',pid)
def select_game(gid):st.session_state['premium_game']=gid;go('Basketbol bülteni')
def profiles():
    d=living.get(); names=d.drop_duplicates('player_id',keep='last').set_index('player_id').player.to_dict();ids=sorted(names,key=lambda k:names[k]);pid=st.selectbox('Oyuncu ara',ids,index=ids.index(st.session_state['profile_id']) if st.session_state.get('profile_id') in ids else 0,format_func=names.get);g=d[d.player_id==pid];st.title(names[pid]);st.caption(f"{g.team.iloc[-1]} · tarihsel arşiv · {g.date.min():%d.%m.%Y} – {g.date.max():%d.%m.%Y}")
    a,b,c=st.tabs(['Genel bakış ve form','Şut profili','Maçlar ve karşılaştırma'])
    with a:
        n=st.radio('Son maç',[5,10,20],horizontal=True);s=mo.summary(g.tail(n));cols=st.columns(3);cols[0].metric('Sayı / maç',f"{s['pts']:.1f}");cols[1].metric('TS%',f"{s['ts']:.1f}%");cols[2].metric('Game Score / 36',f"{s['gs36']:.1f}");st.plotly_chart(px.line(g,x='date',y='GS36',markers=True),use_container_width=True);r=mo.evaluate(g,n,20,15)
        if r:living.detail(d,r,g.date.max().date(),n,20,15)
        else:st.info('Momentum için yeterli örneklem yok.')
    with b:
        s=g[['fgm','fga','fg3m','fg3a','ftm','fta']].sum();f=pd.DataFrame({'Tür':['2 sayı','3 sayı','Serbest atış'],'İsabet':[s.fgm-s.fg3m,s.fg3m,s.ftm],'Deneme':[s.fga-s.fg3a,s.fg3a,s.fta]});st.plotly_chart(px.bar(f,x='Tür',y=['İsabet','Deneme'],barmode='group'),use_container_width=True);st.caption('Gerçek şut koordinatı yok; toplam isabet ve denemeler gösteriliyor.')
    with c:
        st.dataframe(g[['date','team','opponent','minutes','pts','ast','trb','GS']].sort_values('date',ascending=False),hide_index=True);other=st.selectbox('Karşılaştırılacak oyuncu',[i for i in ids if i!=pid],format_func=names.get);st.dataframe(pd.DataFrame({names[pid]:mo.summary(g),names[other]:mo.summary(d[d.player_id==other])}).round(2))
    st.caption('Kaynak: ESPN / SportsDataverse hoopR, yerel box_scores.csv. Rakip ve tempo düzeltmesi yok.')
def story(d=None,compact=False):
    if d is None:d=living.get();st.title('Veri hikâyeleri')
    x=d.groupby('player_id').agg(player=('player','last'),pts=('pts','sum'),fga=('fga','sum'),fta=('fta','sum'),n=('pts','size'));x=x[(x.n>=20)&(x.fga>=100)].copy();x['TS']=50*x.pts/(x.fga+.44*x.fta);x['PPG']=x.pts/x.n
    st.write('**Çok sayı atmak, verimli sayı atmakla aynı şey mi?**');cn.chart(px.scatter(x.reset_index(),x='PPG',y='TS',hover_name='player',size='n',custom_data=['player_id']), 'player','storychart');st.caption(f'{len(x)} oyuncu · en az 20 maç ve 100 şut denemesi · {d.date.min():%d.%m.%Y}–{d.date.max():%d.%m.%Y}. Gözlemsel karşılaştırma, nedensellik değildir.')
def teams():
    d=living.get();st.title('Takım profilleri');team=st.selectbox('Takım',sorted(d.team.unique()));g=d[d.team==team];st.caption('Oyuncu box-score arşivinden hesaplanan takım toplamları; eksik oyuncu satırları toplamları etkileyebilir.');m=g.groupby(['game_id','date']).agg(pts=('pts','sum'),fga=('fga','sum'),fg3a=('fg3a','sum'),fta=('fta','sum')).reset_index().sort_values('date');m['TS']=50*m.pts/(m.fga+.44*m.fta);st.metric('Arşiv maçları',len(m));st.plotly_chart(px.line(m,x='date',y=['pts','fga']),use_container_width=True);st.plotly_chart(px.line(m,x='date',y='TS'),use_container_width=True);st.dataframe(g.groupby('player').agg(Maç=('pts','size'),Sayı=('pts','mean'),Dakika=('minutes','mean')).sort_values('Sayı',ascending=False).round(1))
