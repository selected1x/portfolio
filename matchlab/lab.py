from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import os,re
import streamlit as st
import pandas as pd
from sports_core import DB
import markets as m
import api_sports_basketball as api

def details(g,raw,gid):
    gs=g.set_index('game_id')
    sub=raw[raw.gid==gid]
    if sub.empty:st.info('Henüz oran kaydı yok. Yukarıdaki maç düğmesiyle kontrol edebilirsin.');return
    obs=st.selectbox('Kayıt saati • İstanbul',sorted(sub[m.COL[0]].dropna().unique(),reverse=True),format_func=lambda t:str(pd.Timestamp(t).tz_convert('Europe/Istanbul')))
    if obs is None:return
    sub=sub[sub[m.COL[0]]==obs];q=m.pairs(sub)
    for c,k,n in zip(st.columns(4),['Ham satır','Sağlayıcı','Piyasa ID','Tam grup'],[len(sub),sub.Bookmaker.nunique(),sub['Piyasa ID'].nunique(),len(q)]):c.metric(k,n)
    if gid not in gs.index:st.warning('Fikstür eksik. Maç zamanı ve sonuç karşılaştırması için aynı ID ile fikstürü yükle.')
    elif obs>=pd.Timestamp(gs.loc[gid].start):st.warning('Başlangıçtan sonra kaydedilmiş. Bu kesit yalnızca inceleme içindir. Maç öncesi geçmiş örneklemine alınmaz.')
    with st.expander('Tüm piyasalar ve ham veriler'):
        st.dataframe(sub.groupby(['Piyasa ID','Piyasa']).size().reset_index(name='Satır'),hide_index=True)
        st.dataframe(sub,hide_index=True)
    if q.empty:st.info('Desteklenen tam grup yok.');return
    names=sub.set_index('Piyasa ID')['Piyasa'].to_dict()
    ids=sorted(q.ID.unique())
    mid=st.selectbox('Piyasa',ids,index=ids.index(4) if 4 in ids else 0,format_func=lambda i:f'{m.SCOPES[m.TYPES[i][1]]} · {m.TYPES[i][0]} · {names[i]} (#{i})')
    sel=q[q.ID==mid];kind,period=m.TYPES[mid]
    if sel['Çizgi'].notna().any():
        lines=sorted(sel['Çizgi'].unique())
        best=sel.groupby('Çizgi').size()
        default=min(lines,key=lambda x:(-best[x],abs(x-lines[len(lines)//2])))
        line=st.selectbox('Çizgi',lines,index=lines.index(default),format_func=lambda x:f"{x:g}  ·  {best[x]} sağlayıcı")
        sel=sel[sel['Çizgi']==line]
    labels={'Ev / Üst':'Üst','Dep. / Alt':'Alt'} if 'toplam' in kind.lower() else {'Ev / Üst':'Ev','Dep. / Alt':'Dep.'}
    st.dataframe(sel.drop(columns=['gid','ts','ID']).dropna(axis=1,how='all').rename(columns=labels).round(2),hide_index=True)
    st.caption('İlk seçenek yüzdesi, ters oranların toplamına bölünerek hesaplanır. Tam çizgide iade ihtimali modellenmez. Eksik veya çelişkili gruplar ham tabloda kalır.')
    if kind=='Handikap':st.info('CSV’de iki taraf aynı işaretle listeleniyor. Aynı etiketler eşleştirildi. Geçmiş kıyasında çizgi ev skoruna eklenir.')
    if gid not in gs.index or obs>=pd.Timestamp(gs.loc[gid].start):return
    st.subheader('Benzer geçmiş maçlar')
    book=st.selectbox('Sağlayıcı',list(sel.Kaynak))
    reg=False
    if mid in (2,3,4):
        scope=st.selectbox('Sağlayıcının uzatma kuralı',['Henüz doğrulanmadı','Uzatma dahil','Normal süre'])
        if scope=='Henüz doğrulanmadı':return
        reg=scope=='Normal süre'
    if kind=='Handikap' and not st.checkbox('Ev takımına uygulanan işareti doğruladım'):return
    if period==2:st.caption('İkinci yarı Q3 ve Q4 toplamıdır. Uzatma dahil edilmez.')
    tol=st.slider('Her oran için tolerans',0.,.50,.10,.01)
    if st.button('Geçmişi karşılaştır'):
        h=m.history(m.pairs(raw),g,sel[sel.Kaynak==book].iloc[0],tol,reg)
        st.caption('Aynı lig, sağlayıcı, piyasa ve çizgi. Önceki günlerde tamamlanan maçların başlangıçtan önce alınmış son tam kaydı kullanılır.')
        if h.empty:st.info('Eşleşme yok. Geçmiş maç skorlarının yanında maç öncesi oran kayıtları da gerekir.');return
        st.metric('Eşleşen maç',len(h))
        if len(h)<30:st.warning('Küçük örneklem. Yüzdeler kolay değişebilir.')
        freq=h['Sonuç'].value_counts().rename('Adet').to_frame()
        freq['Geçmiş %']=(100*freq.Adet/len(h)).round(1)
        st.dataframe(freq);st.dataframe(h,hide_index=True)
