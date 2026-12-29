import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date,timedelta
from types import SimpleNamespace
from pathlib import Path
import sqlite3
import kaggle_local as k
from nba8 import history
import analysis11 as a
import experience11 as ux
from sports_core import DB

@st.cache_data(ttl=60)
def health(path,stamp):
    with k.connect(path,True) as c:
        tables={r[0] for r in c.execute('show tables').fetchall()}
        out=[]
        for t in k.FILES:
            if t not in tables: out.append((t,None,None));continue
            n,u=c.execute(f'select count(*),count(distinct ml_id) from {t}').fetchone()
            out.append((t,n,u))
        last=c.execute("select max(try_cast(gameDateTimeEst as date)) from games where gameType='Regular Season' and try_cast(homeScore as int)<>try_cast(awayScore as int)").fetchone()[0] if 'games' in tables else None
    return out,last

def data_status():
    ux.hero('Veri merkezi','Kaynakların durumunu, kapsamını ve güncelliğini kontrol et.')
    st.write('Yerel dosyalar · Bu ekran veri değiştirmez.')
    c,d=st.columns(2)
    for col,p in [(c,k.DB),(d,DB)]:
        col.metric(p.name,f'{p.stat().st_size/1024**2:,.1f} MB' if p.exists() else 'Bulunamadı')
    if k.DB.exists():
        try:
            rows,last=health(str(k.DB),k.DB.stat().st_mtime_ns)
            st.metric('Son tamamlanmış normal sezon maçı',str(last or 'Bilinmiyor'))
            st.dataframe(pd.DataFrame(rows,columns=['Tablo','Satır','Benzersiz maç ID']),hide_index=True,use_container_width=True)
            st.caption('Oyuncu ve takım tablolarında aynı maç ID birden fazla satırda doğal olarak bulunur. Bu kontrol tek başına veri doğruluğunu kanıtlamaz.')
        except Exception as e:st.warning(f'Arşiv okunamadı: {e}')
    else:st.info('NBA arşivini mevcut proje klasörüne koy veya Kaggle NBA bölümünden aktar.')
    if DB.exists():
        try:
            with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
                st.write('SQLite hızlı bütünlük kontrolü:',c.execute('pragma quick_check').fetchone()[0])
        except Exception as e:st.warning(str(e))

def landing():
    ux.hero('MATCHLAB / 11','Sporu izlemenin ötesinde. Veriyi keşfet, karşılaştır, öğren.')
    st.caption('NBA araştırma merkezi  /  Yerel arşiv + günlük bülten')
    c,d,e=st.columns(3)
    c.metric('NBA arşivi','Hazır' if k.DB.exists() else 'Eksik')
    d.metric('Günlük bülten','Hazır' if DB.exists() else 'Yeni')
    e.metric('Akademi','İnteraktif')
    for col,title,desc,target in [(c,'01 / Maç merkezi','Günlük fikstür ve maç analizi.','Basketbol bülteni'),(d,'02 / NBA keşif','Tarihsel takım ve oyuncu verileri.','NBA keşif'),(e,'03 / Akademi','Metrikleri deneyerek öğren.','MatchLab Akademi')]:
        with col:
            with st.container(border=True):
                st.subheader(title);st.write(desc)
                st.button('Keşfet',key='go'+target,on_click=lambda t=target:st.session_state.update(nav11=t))
    st.info('İlk kez kullanıyorsan NBA keşif ile başla. Yerel arşiv varsa API anahtarı gerekmez.')

def explorer():
    ux.hero('NBA keşif','Zamanı geri al. Takımları ve oyuncuları aynı tarih kesitinde incele.')
    if not k.DB.exists():st.info('nba.duckdb bulunamadı. Kaggle NBA bölümünden arşivi aktar.');return
    day=st.date_input('Analiz tarihi · bu gün hariç',date.today(),key='explore_day')
    path,stamp=str(k.DB),k.DB.stat().st_mtime_ns
    df=history(path,stamp,day)
    if df.empty:st.info('Bu tarihten önce maç yok.');return
    names=sorted(set(df.host.dropna())|set(df.visitor.dropna()))
    if len(names)<2:st.info('Yeterli takım yok.');return
    c,d,e=st.columns([2,2,1]);home=c.selectbox('Birinci takım',names,key='exhome');away=d.selectbox('İkinci takım',[x for x in names if x!=home],key='exaway');n=e.selectbox('Son maç',[5,10,20,30],index=2)
    v=SimpleNamespace(home=home,away=away,tr=pd.Timestamp(day,tz='America/New_York'))
    a.render(v,n)
