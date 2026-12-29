import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import html
from pathlib import Path
import momentum as mo
import ultimate12 as u
ROOT=Path(__file__).parent
@st.cache_data(max_entries=3)
def data(stamp):return mo.prepare(pd.read_csv(ROOT/'box_scores.csv'))
@st.cache_data(max_entries=12)
def results(stamp,cut,n,ref,threshold):return mo.wall(data(stamp),cut,n,ref,threshold)
def get():
    p=ROOT/'box_scores.csv';return data(p.stat().st_mtime_ns)
def go(page):st.session_state['nav12']=page

def dashboard():
    st.title('MATCHLAB / LIVING INTELLIGENCE');st.caption('Araştır · Karşılaştır · Öğren')
    d=get();a,b,c=st.columns(3);a.metric('Oyuncu',d.player_id.nunique());b.metric('Oyuncu-maç',len(d));c.metric('Arşiv son günü',str(d.date.max().date()))
    st.warning('Tarihsel oyuncu arşivi • canlı form değildir.')
    r=results((ROOT/'box_scores.csv').stat().st_mtime_ns,d.date.max().date(),5,20,15)
    r=[x for x in r if (d.date.max()-x['date']).days<=30]
    if r:
        st.subheader('Arşivdeki son form keşifleri')
        for col,x in zip(st.columns(3),sorted(r,key=lambda x:x['score'],reverse=True)[:3]):
            with col:
                st.metric(x['player'],f"{x['score']:+.1f}",x['state']);st.caption(f"{x['date']:%d.%m.%Y} · {x['n']} / {x['ref_n']} maç")
    st.button('Oyuncu momentum duvarını aç',on_click=go,args=('Momentum duvarı',),type='primary')
    for col,items in zip(st.columns(3),[['Basketbol bülteni','NBA keşif','Oyuncu atlası'],['Periyot laboratuvarı','Araştırma stüdyosu','Model laboratuvarı'],['MatchLab Akademi','Taktik laboratuvarı','Simülasyon laboratuvarı']]):
        with col:
            for item in items:st.button(item,on_click=go,args=(item,),key='living'+item,use_container_width=True)

def momentum():
    st.title('Player Momentum Wall');st.caption('HESAPLANMIŞ TARİHSEL VERİ · ESPN / SportsDataverse hoopR · deneysel metodoloji 1.0')
    d=get();a,b,c,e=st.columns(4);cut=a.date_input('Arşiv tarihi',d.date.max().date(),min_value=d.date.min().date(),max_value=d.date.max().date());n=b.selectbox('Son maç',[3,5,10,20],index=1);ref=c.selectbox('Önceki referans',[10,20,40,82],index=1);threshold=e.slider('Durum eşiği',10,40,15)
    r=results((ROOT/'box_scores.csv').stat().st_mtime_ns,cut,n,ref,threshold)
    # exclude players whose last appearance is stale relative to chosen date
    r=[x for x in r if (pd.Timestamp(cut)-x['date']).days<=30]
    st.caption('Son görünümü 30 günden eski oyuncular listelenmez. Referans son pencereyi içermez; en az 10 referans maçı ve her pencerede ortalama 15 dakika gerekir.')
    if not r:st.info('Bu tarih ve filtrelerde yeterli örneklem yok.');return
    f=pd.DataFrame([dict(player=x['player'],team=x['team'],state=x['state'],score=x['score'],GS36=x['recent']['gs36'],TS=x['recent']['ts'],minutes=x['recent']['minutes'],player_id=x['player_id']) for x in r]);st.metric('Uygun oyuncu',len(f))
    tab,universe=st.tabs(['Oyuncu duvarı','Lig evreni'])
    with universe:
        axes=['score','GS36','TS','minutes'];a,b=st.columns(2);xx=a.selectbox('X',axes,index=2);yy=b.selectbox('Y',axes,index=1);st.plotly_chart(px.scatter(f,x=xx,y=yy,color='state',hover_name='player',hover_data=['team'],size='minutes'),use_container_width=True)
    with tab:
        a,b,c=st.columns(3);state=a.selectbox('Durum',['Tümü','ON FIRE','COLD STREAK','STABLE']);team=b.selectbox('Takım',['Tümü']+sorted(f.team.unique()));search=c.text_input('Oyuncu ara');animate=st.checkbox('Hareketli kartlar',True)
        rr=[x for x in r if (state=='Tümü' or x['state']==state) and (team=='Tümü' or x['team']==team) and search.casefold() in x['player'].casefold()];order=st.radio('Sıralama',['Yükselen','Düşen'],horizontal=True);rr.sort(key=lambda x:x['score'],reverse=order=='Yükselen')
        if not rr:st.info('Eşleşen oyuncu yok.');return
        page=st.number_input('Sayfa',1,max(1,(len(rr)+11)//12),1)
        st.markdown('''<style>@keyframes mlpulse{50%{box-shadow:0 0 14px var(--glow)}} .mlcard{border:1px solid var(--glow);border-radius:16px;padding:15px;min-height:125px}.mlanim{animation:mlpulse 2.8s infinite}@media(prefers-reduced-motion:reduce){.mlanim{animation:none}}</style>''',unsafe_allow_html=True)
        for i,x in enumerate(rr[(page-1)*12:page*12]):
            if i%3==0:cols=st.columns(3)
            with cols[i%3]:
                color={'ON FIRE':'#e88743','COLD STREAK':'#75b9ed','STABLE':'#84949e'}[x['state']];name=html.escape(x['player']);teamname=html.escape(x['team']);st.markdown(f'<div class="mlcard {"mlanim" if animate and x["state"]!="STABLE" else ""}" style="--glow:{color}"><small>{teamname} · {x["state"]}</small><h3>{name}</h3><strong style="color:{color}">{x["score"]:+.1f}</strong> momentum</div>',unsafe_allow_html=True);st.line_chart(x['trend'],height=95);st.caption(f"{x['date']:%d.%m.%Y} · {n}/{x['ref_n']} maç")
                if st.button('İncele',key='mom'+str(x['player_id'])):st.session_state['momdetail']=x['player_id']
                import connected as cn
                cn.link('player',x['player_id'],'Tam profil','momprofile'+str(x['player_id']))
        ids={x['player_id']:x for x in rr};selected=st.session_state.get('momdetail');x=ids.get(selected,rr[0]);detail(d,x,cut,n,ref,threshold)
    with st.expander('Metodoloji ve sınırlar'):
        st.write('Game Score/36: toplam Hollinger Game Score × 36 / toplam dakika. Momentum = 100 × (son GS36 − referans GS36) / max(5, |referans GS36|). Bu normalleştirilmiş değişim skorudur, yüzde artış veya olasılık değildir. ON FIRE/COLD STREAK için eşik ve maçların en az %60’ında aynı yönde değişim gerekir. Rakip, rol ve tempo düzeltmesi yoktur; eşikler tarihsel olarak kalibre edilmemiştir. STABLE yalnız eşik aşılmadığını belirtir.')
        st.write('GS = PTS + .4 FGM − .7 FGA − .4(FTA−FTM) + .7 ORB + .3 DRB + STL + .7 AST + .7 BLK − .4 PF − TOV.')

def detail(d,x,cut,n,ref,threshold):
    st.subheader(x['player']+' · Performans anatomisi');a,b,c=st.columns(3);a.metric('Game Score / 36',f"{x['recent']['gs36']:.1f}",f"{x['delta']:+.1f}");b.metric('Dakika / maç',f"{x['recent']['minutes']:.1f}",f"{x['recent']['minutes']-x['reference']['minutes']:+.1f}");c.metric('TS%',f"{x['recent']['ts']:.1f}%")
    st.write(f"Son {n} maçın {x['up']} tanesinde referans GS36 üzerinde, {x['down']} tanesinde altında. Referans: {x['ref_n']} önceki maç.")
    st.dataframe(pd.DataFrame({'Son dönem':x['recent'],'Referans':x['reference']}).round(2));st.plotly_chart(go.Figure(go.Waterfall(x=['Referans sayı','Dakika etkisi','Üretim hızı etkisi','Son sayı'],measure=['absolute','relative','relative','total'],y=[x['reference']['pts'],x['minutes_effect'],x['rate_effect'],0])),use_container_width=True);st.caption('Sayı/maç değişiminin tam cebirsel ayrıştırması; nedensel etki değildir.')
    g=d[(d.player_id==x['player_id'])&(d.date<=pd.Timestamp(cut))];rows=[]
    for i in range(n+10,len(g)+1):
        z=mo.evaluate(g.iloc[:i],n,ref,threshold)
        if z:rows.append({'Tarih':z['date'],'Momentum':z['score'],'Durum':z['state']})
    if rows:st.plotly_chart(px.line(pd.DataFrame(rows),x='Tarih',y='Momentum',markers=True,hover_data=['Durum']),use_container_width=True)
    st.button('İlgili verimlilik dersini aç',key='momlearn',on_click=go,args=('MatchLab Akademi',))
