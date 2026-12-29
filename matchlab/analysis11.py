import experience11 as ux
import plotly.express as px
import pandas as pd
import streamlit as st
import kaggle_local as k
from nba8 import history,identify
from update9 import FIELDS
from collections import defaultdict,deque
from itertools import groupby

def test_form(games,n):
    memory=defaultdict(lambda:deque(maxlen=n))
    rows=[]
    for day,group in groupby(games.sort_values('dt').itertuples(),lambda x:x.dt):
        batch=list(group)
        for r in batch:
            h,a=memory[r.h],memory[r.a]
            if len(h)==len(a)==n and sum(h)!=sum(a):
                win=r.hs>r.vs
                rows.append((day,r.host,r.visitor,r.host if sum(h)>sum(a) else r.visitor,(sum(h)>sum(a))==win,win))
        for r in batch:
            memory[r.h].append(r.hs-r.vs)
            memory[r.a].append(r.vs-r.hs)
    return pd.DataFrame(rows,columns=['Tarih','Ev','Deplasman','Form lideri','Doğru','Ev kazandı'])

@st.cache_data(max_entries=12,show_spinner=False)
def trial(path,stamp,day,n):
    return test_form(history(path,stamp,day).head(3000),n).tail(1000)

@st.cache_data(max_entries=48,show_spinner=False)
def logs(path,stamp,ids,team):
    with k.connect(path,True) as c:
        x=c.execute('select ml_id,personId,firstName,lastName,'+','.join(FIELDS)+
            ' from players where ml_id in (select unnest(?)) and try_cast(playerteamId as bigint)=?', [list(ids),int(team)]).df()
    for col in FIELDS:x[col]=pd.to_numeric(x[col],errors='coerce')
    x=x[x.numMinutes>0].drop_duplicates(['ml_id','personId']).copy()
    x['Oyuncu']=(x.firstName.fillna('')+' '+x.lastName.fillna('')).str.strip()
    x['EFF']=x.points+x.reboundsTotal+x.assists+x.steals+x.blocks-x.fieldGoalsAttempted+x.fieldGoalsMade-x.freeThrowsAttempted+x.freeThrowsMade-x.turnovers
    denom=2*(x.fieldGoalsAttempted+.44*x.freeThrowsAttempted)
    x['TS %']=100*x.points/denom.where(denom>0)
    return x.rename(columns=dict(numMinutes='Dakika',points='Sayı',assists='Asist',reboundsTotal='Ribaund'))

@st.cache_data(max_entries=50,show_spinner=False)
def advanced(path,stamp,ids,team):
    with k.connect(path,True) as c:
        x=c.execute("""select ml_id,teamId,fieldGoalsAttempted fga,fieldGoalsMade fgm,
        freeThrowsAttempted fta,threePointersMade th,reboundsOffensive orb,turnovers tov
        from teams where ml_id in (select unnest(?))""",[list(ids)]).df()
        cols={r[0].lower() for r in c.execute('describe teams_ext').fetchall()}
        if {'teamid','pace'}<=cols:
            tempo=c.execute('select ml_id,try_cast(pace as double) as pace from teams_ext where ml_id in (select unnest(?)) and try_cast(teamId as bigint)=?',[list(ids),int(team)]).df().drop_duplicates('ml_id').set_index('ml_id').pace
        else:tempo=pd.Series(dtype=float)
    x=x.apply(pd.to_numeric,errors='coerce').dropna().drop_duplicates(['ml_id','teamId'])
    x['poss']=x.fga+.44*x.fta-x.orb+x.tov
    x=x[x.poss>0].copy()
    x['tempo']=x.groupby('ml_id').poss.transform('mean')
    x['pace']=x.ml_id.map(tempo)
    return x[(x.teamId==int(team))&(x.groupby('ml_id').teamId.transform('size')==2)].set_index('ml_id')

def sides(df,t):
    f=df[(df.h==t)|(df.a==t)].copy()
    f['Ev']=f.h==t
    f['Attığı']=f.hs.where(f.Ev,f.vs)
    f['Yediği']=f.vs.where(f.Ev,f.hs)
    f['Fark']=f.Attığı-f.Yediği
    return f

def player_ui(path,stamp,f,t):
    x=logs(path,stamp,tuple(f.ml_id.tolist()),t)
    if x.empty:st.info('Süre almış oyuncu kaydı bulunamadı.');return
    x['Tarih']=x.ml_id.map(f.set_index('ml_id').dt)
    metrics=['Dakika','Sayı','Ribaund','Asist','EFF','TS %']
    g=x.groupby(['personId','Oyuncu'])
    summary=g[metrics].mean()
    summary.insert(0,'Maç',g.size())
    summary['EFF örnek']=g.EFF.count()
    summary['EFF sapma']=g.EFF.std()
    summary=summary.sort_values('EFF',ascending=False).round(1).reset_index()
    st.dataframe(summary.drop(columns='personId'),hide_index=True,use_container_width=True)
    st.caption('Takımın seçilen maçlarında süre alan oyuncular. EFF sapması düşükse değerler birbirine yakındır. TS yüzdesi maç yüzdelerinin ortalamasıdır. Eksik değerler dışarıda kalır. Güncel kadro bilgisi içermez.')
    if summary.empty:return
    left,right=st.columns(2)
    names=dict(zip(summary.personId,summary.Oyuncu))
    pid=left.selectbox('Oyuncu',list(names),format_func=names.get)
    metric=right.selectbox('Grafik',['EFF']+metrics[:4]+['TS %'])
    z=x[x.personId==pid].sort_values('Tarih').set_index('Tarih')[metrics]
    fig=px.line(z.reset_index(),x='Tarih',y=metric,markers=True,title=f'{names[pid]} · {metric}')
    st.plotly_chart(fig,use_container_width=True)
    st.download_button('Oyuncu geçmişini indir',z.to_csv().encode('utf-8-sig'),'oyuncu.csv')
    if len(z)>=10 and z[metric].tail(10).notna().all():
        change=z[metric].tail(5).mean()-z[metric].iloc[-10:-5].mean()
        st.write(f'{names[pid]} · Son 5 maçın {metric} ortalaması {z[metric].tail(5).mean():.1f}. Önceki 5 maça göre değişim {change:+.1f}.')
    else:st.caption('İki beş maçlık dönemi kıyaslamak için 10 tam gözlem gerekir.')
    st.dataframe(z.iloc[::-1].round(1),use_container_width=True)

def render(v,n):
    if not k.DB.exists():
        st.info('NBA arşivi bulunamadı. Arşivi güncelle bölümünden mevcut arşivi kur.')
        return
    path,stamp=str(k.DB),k.DB.stat().st_mtime_ns
    day=v.tr.tz_convert('America/New_York').date()
    df=history(path,stamp,day)
    names=[v.home,v.away]
    ids=[identify(df,x) for x in names]
    if None in ids or len(set(ids))!=2:st.info('Takım adları eşleşmedi. Kaggle NBA ekranını kullanabilirsin.');return
    full=[sides(df,t) for t in ids]
    games=[f.head(n) for f in full]
    if any(f.empty for f in games):
        st.info('İki takım için yeterli geçmiş kayıt bulunamadı.');return
    st.caption(f'NBA  /  Normal sezon  ·  {day:%d.%m.%Y} öncesi, ABD Doğu saati  ·  Arşivde son sonuç {df.dt.max():%d.%m.%Y}')
    for col,name,f in zip(st.columns(2),names,games):
        with col:
            wins=int((f.Fark>0).sum())
            st.metric(name,f'{wins} G  ·  {len(f)-wins} M',f'{f.Fark.mean():+.1f} sayı / maç')
            st.write(f'Attığı **{f.Attığı.mean():.1f}**  ·  Yediği **{f.Yediği.mean():.1f}**')
            gap=(day-f.dt.max().date()).days-1
            st.caption(f'Son kayıt {f.dt.max():%d.%m} · '+('Arka arkaya iki gün' if gap==0 else f'Arada {gap} gün'))
    delta=games[0].Fark.mean()-games[1].Fark.mean()
    if delta:
        st.info(f'{names[int(delta<0)]} maç başına sayı farkında {abs(delta):.1f} sayı önde. {names[int(games[1].Yediği.mean()<games[0].Yediği.mean())]} maç başına daha az sayı yedi.' if games[0].Yediği.mean()!=games[1].Yediği.mean() else f'Ortalama sayı farkında {names[int(delta<0)]} önde.')
    st.caption('Süreler normal sezon kayıtları arasındadır. Diğer maçlar veya eksik arşiv gerçek dinlenme süresini değiştirebilir. Form farkı skor tahmini değildir.')
    section=st.radio('Maç analizi',['Genel bakış','Takımlar','Oyuncu formu','Maç geçmişi','Sıralama','Geçmiş test'],horizontal=True)
    if section=='Genel bakış':
        ux.match_overview(names,games)
    elif section=='Takımlar':
        rows=[]
        for i,(name,f,t) in enumerate(zip(names,games,ids)):
            h=full[i][full[i].Ev==(i==0)].head(n)
            rows.append([name,'Ev' if i==0 else 'Deplasman',len(h),int((h.Fark>0).sum()),h.Attığı.mean(),h.Yediği.mean(),h.Fark.mean()])
        st.markdown('#### Ev ve deplasman performansı')
        st.dataframe(pd.DataFrame(rows,columns=['Takım','Saha','Maç','Galibiyet','Attığı','Yediği','Fark']).round(1),hide_index=True,use_container_width=True)
        st.markdown('#### Sayı farkı · eskiden yeniye')
        ux.form_chart(names,games)
        rows=[]
        for name,f,t in zip(names,games,ids):
            z=advanced(path,stamp,tuple(f.ml_id.tolist()),t).join(f.set_index('ml_id')[['Attığı','Yediği']])
            if not len(z) or not z.fga.sum():continue
            rows.append([name,len(z),z.pace.mean(),int(z.pace.count()),z.tempo.mean(),100*z.Attığı.sum()/z.tempo.sum(),100*z.Yediği.sum()/z.tempo.sum(),100*(z.fgm.sum()+.5*z.th.sum())/z.fga.sum(),100*z.Attığı.sum()/(2*(z.fga.sum()+.44*z.fta.sum()))])
        if rows:
            st.markdown('#### Hücum ve savunma')
            st.dataframe(pd.DataFrame(rows,columns=['Takım','Maç','Pace','Pace örnek','Hücum / maç','Hücum rating','Savunma rating','eFG %','TS %']).round(1),hide_index=True,use_container_width=True)
            st.caption('İki takımın verisi tam olan son örnekler. Hücum sayısı tahmini = şut denemesi + 0,44 × serbest atış denemesi − hücum ribaundu + top kaybı. İki tarafın ortalaması kullanılır. Rating 100 hücum başına atılan veya yenilen sayıdır. Hücum / maç uzatmaları içerir. Pace, gelişmiş tablodaki 48 dakikalık tempo ortalamasıdır.')
        else:st.info('Gelişmiş hesap için iki takımın şut ve top kaybı kayıtları gerekiyor.')
    elif section=='Oyuncu formu':
        i=names.index(st.radio('Takım',names,horizontal=True))
        player_ui(path,stamp,games[i],ids[i])
    elif section=='Maç geçmişi':
        mode=st.radio('Göster',['Karşılıklı']+names,horizontal=True)
        z=df[df.h.isin(ids)&df.a.isin(ids)].head(n) if mode=='Karşılıklı' else games[names.index(mode)]
        st.dataframe(z[['dt','host','hs','vs','visitor']].set_axis(['Tarih','Ev sahibi','Ev','Dep.','Deplasman'],axis=1),hide_index=True,use_container_width=True)
    elif section=='Sıralama':
        start=pd.Timestamp(day.year-int(day.month<7),7,1)
        st.caption(f'{start:%d.%m.%Y} sonrası arşiv sonuçları · Galibiyet yüzdesine göre')
        st.dataframe(k.standings(df[df.dt>=start]),hide_index=True,use_container_width=True)
    else:
        st.write(f'NBA genelinde her maçtan önce iki takımın önceki {n} normal sezon maçındaki ortalama sayı farkı karşılaştırılır. Yüksek olan takım seçilir. Aynı günün sonuçları, eksik örnekler ve eşitlikler dışarıda kalır.')
        z=trial(path,stamp,day,n)
        if z.empty:st.info('Yeterli maç yok.');return
        for c,title,val in zip(st.columns(3),['Test edilen maç','Form isabeti','Hep ev sahibi seçilirse'],[len(z),f"%{100*z.Doğru.mean():.1f}",f"%{100*z['Ev kazandı'].mean():.1f}"]):c.metric(title,val)
        st.caption('Son 3.000 kayıt içinde en güncel 1.000 uygun maç. Bu test oran, kârlılık veya oyuncu bazlı tahmin ölçmez.')
        st.dataframe(z.iloc[::-1],hide_index=True,use_container_width=True)
