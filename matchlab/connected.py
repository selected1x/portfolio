import streamlit as st
import pandas as pd
import unicodedata
import living_ui as living
import momentum as mo
import plotly.express as px

def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',str(s).casefold()) if not unicodedata.combining(c)).replace('ı','i')
def go(page,kind=None,ident=None):
    old=(st.session_state.get('nav12','Ana merkez'),st.session_state.get('entity_kind'),st.session_state.get('entity_id'))
    new=(page,kind,ident)
    if old!=new:st.session_state.setdefault('ml_history',[]).append(old)
    st.session_state.update(nav12=page,entity_kind=kind,entity_id=ident)
def back():
    h=st.session_state.get('ml_history',[])
    if h:
        p,k,i=h.pop();st.session_state.update(nav12=p,entity_kind=k,entity_id=i)
def entity(kind,ident):go('Bağlantılı profil',kind,ident)
def link(kind,ident,label,key):st.button(str(label),key=key,on_click=entity,args=(kind,ident),help='Ayrıntıyı aç')
def add(kind,ident):
    x=st.session_state.setdefault('ml_compare',[]);v=(kind,ident)
    if v not in x:x.append(v)
def nav():
    a,b,c=st.columns([1,2,2]);a.button('← Geri',on_click=back,disabled=not st.session_state.get('ml_history'));b.caption('MatchLab / '+st.session_state.get('nav12','Ana merkez'));c.button('Karşılaştırma listesi',on_click=go,args=('Karşılaştırma',))
    q=st.sidebar.text_input('Global arama',key='ml_search')
    if q.strip():
        d=living.get(); p=d.drop_duplicates('player_id',keep='last');matches=p[p.player.map(norm).str.contains(norm(q),regex=False)]
        with st.sidebar:
            for r in matches.head(8).itertuples():link('player',r.player_id,r.player,'searchp'+str(r.player_id))
            for t in sorted(d.team.unique()):
                if norm(q) in norm(t):link('team',t,t,'searcht'+t)
            for m in ['TS%','Game Score','Pace','EFF','eFG%']:
                if norm(q) in norm(m):link('metric',m,m,'searchm'+m)

def chart(fig,kind,key):
    e=st.plotly_chart(fig,key=key,on_select='rerun',selection_mode='points',use_container_width=True)
    pts=e.selection.points
    if pts and pts[0].get('customdata'):
        ident=pts[0]['customdata'][0];link(kind,ident,'Seçilen kaydı aç',key+'open')
def profile():
    d=living.get();k=st.session_state.get('entity_kind');i=st.session_state.get('entity_id')
    if k=='metric':
        st.title(str(i));st.write({'TS%':'Sayı / (2 × (FGA + 0.44 × FTA)) × 100','Game Score':'Box-score temelli üretim ölçüsü.','Pace':'48 dakika başına tahmini hücum sayısı.','EFF':'Olumlu box-score katkıları eksi olumsuz katkılar.','eFG%':'(FGM + 0.5 × 3PM) / FGA × 100'}.get(i,''));st.button('Akademiyi aç',on_click=go,args=('MatchLab Akademi',));return
    if k=='player':g=d[d.player_id.astype(str)==str(i)]
    elif k=='team':g=d[d.team==i]
    elif k=='game':g=d[d.game_id.astype(str)==str(i)]
    else:g=d.iloc[:0]
    if g.empty:st.warning('Bu kimlik için yerel oyuncu arşivinde kayıt yok. Geri dönebilirsin.');return
    st.title(g.player.iloc[-1] if k=='player' else str(i) if k=='team' else 'Maç · '+str(g.date.iloc[0].date()));st.caption('Tarihsel box-score arşivi · '+str(g.date.max().date()))
    if k in ('player','team'):st.button('Karşılaştırmaya ekle',on_click=add,args=(k,i))
    if k=='player':
        link('team',g.team.iloc[-1],g.team.iloc[-1],'profileteam');s=mo.summary(g.tail(20));st.write(s);link('metric','TS%','TS% nasıl hesaplanır?','profilets');chart(px.line(g,x='date',y='GS36',markers=True,custom_data=['game_id']),'game','playertrend')
    elif k=='team':
        m=g.groupby(['game_id','date']).pts.sum().reset_index();chart(px.line(m,x='date',y='pts',markers=True,custom_data=['game_id']),'game','teamtrend')
    else:
        for t in g.team.unique():link('team',t,t,'gameteam'+t)
    if k!='player':
        for r in g.drop_duplicates('player_id').sort_values('pts',ascending=False).head(30).itertuples():link('player',r.player_id,r.player,'roster'+str(r.player_id))
    if k!='game':
        for r in g.sort_values('date',ascending=False).drop_duplicates('game_id').head(20).itertuples():link('game',r.game_id,f'{r.date:%d.%m.%Y} · {r.team} / {r.opponent}','game'+str(r.game_id))
def compare():
    d=living.get();st.title('Karşılaştırma listesi');rows=[]
    for j,(k,i) in enumerate(st.session_state.get('ml_compare',[])):
        g=d[d.player_id.astype(str)==str(i)] if k=='player' else d[d.team==i]
        if g.empty:continue
        name=g.player.iloc[-1] if k=='player' else i;link(k,i,name,'cmp'+str(j));s=mo.summary(g) if k=='player' else {'maç':g.game_id.nunique(),'toplam sayı':g.pts.sum()};rows.append(dict(varlık=name,tür=k,**s))
    if rows:st.dataframe(pd.DataFrame(rows))
    else:st.info('Profillerden karşılaştırmaya oyuncu veya takım ekle.')
