from pathlib import Path
import streamlit as st
import pandas as pd
import duckdb
import kaggle_local as k

@st.cache_data(max_entries=6,show_spinner=False)
def history(path,stamp,day):
    with k.connect(Path(path),True) as c:
        return c.execute("""select ml_id, cast(gameDateTimeEst as date) dt,
        hometeamId h, awayteamId a,concat_ws(' ',hometeamCity,hometeamName) host,
        concat_ws(' ',awayteamCity,awayteamName) visitor,
        try_cast(homeScore as int) hs,try_cast(awayScore as int) vs
        from games where gameType='Regular Season' and try_cast(gameDateTimeEst as date) < ?
        and try_cast(homeScore as int)<>try_cast(awayScore as int)
        order by dt desc""",[day]).df()

def identify(df,name):
    name=name.strip().replace('Los Angeles Clippers','LA Clippers').replace('LA Lakers','Los Angeles Lakers')
    ids=set(df.loc[df.host.str.lower()==name.lower(),'h'])|set(df.loc[df.visitor.str.lower()==name.lower(),'a'])
    return next(iter(ids)) if len(ids)==1 else None

@st.cache_data(max_entries=40,show_spinner=False)
def roster(path,stamp,ids,team):
    cols='numMinutes points reboundsTotal assists steals blocks fieldGoalsAttempted fieldGoalsMade freeThrowsAttempted freeThrowsMade turnovers'.split()
    with k.connect(Path(path),True) as c:
        x=c.execute('select ml_id, personId, firstName,lastName,'+','.join(cols)+
           ' from players where ml_id in (select unnest(?)) and try_cast(playerteamId as bigint)=?', [list(ids),int(team)]).df()
    for col in cols:x[col]=pd.to_numeric(x[col],errors='coerce')
    x=x[x.numMinutes>0].copy()
    if x.empty:return pd.DataFrame()
    x['Oyuncu']=(x.firstName.fillna('')+' '+x.lastName.fillna('')).str.strip()
    x['EFF']=x.points+x.reboundsTotal+x.assists+x.steals+x.blocks-x.fieldGoalsAttempted+x.fieldGoalsMade-x.freeThrowsAttempted+x.freeThrowsMade-x.turnovers
    return x.drop_duplicates(['personId','ml_id']).groupby(['personId','Oyuncu']).agg(
      Maç=('ml_id','size'),Dakika=('numMinutes','mean'),Sayı=('points','mean'),Ribaund=('reboundsTotal','mean'),Asist=('assists','mean'),EFF=('EFF','mean'),Örnek=('EFF','count')).reset_index().drop(columns='personId').sort_values('EFF',ascending=False).round(1)

def render(v,n):
    if not k.DB.exists():
        st.info('Yerel arşivi görmek için V8 dosyalarını nba.duckdb ile aynı klasöre koy.')
        return
    try:
        day=v.tr.tz_convert('America/New_York').date()
        path=str(k.DB)
        stamp=k.DB.stat().st_mtime_ns
        df=history(path,stamp,day)
        names=[v.home,v.away]
        ids=[identify(df,t) for t in names]
        if None in ids or ids[0]==ids[1]:
            st.info('İki takım da güvenle eşleştirilemedi. Kaggle NBA bölümünden kontrol edebilirsin.')
            return
        st.caption(f'Kaggle NBA · {day:%d.%m.%Y} öncesi normal sezon maçları · ABD Doğu tarihi · Son maçlar önceki sezonlara uzanabilir.')
        rows=[]
        games=[]
        for name,team in zip(names,ids):
            f=df[(df.h==team)|(df.a==team)].head(n).copy()
            own=f.hs.where(f.h==team,f.vs)
            opp=f.vs.where(f.h==team,f.hs)
            rows.append([name,len(f),int((own>opp).sum()),round(own.mean(),1),round(opp.mean(),1),round((own-opp).mean(),1)])
            games.append(f)
        st.dataframe(pd.DataFrame(rows,columns=['Takım','Maç','Galibiyet','Attığı / maç','Yediği / maç','Fark / maç']),hide_index=True,use_container_width=True)
        section=st.radio('Arşiv analizi',['Oyuncu formu','Son maçlar','Karşılıklı maçlar','Sıralama'],horizontal=True)
        def show(f):
            if f.empty:st.info('Bu aralıkta maç bulunamadı.');return
            st.dataframe(f[['dt','host','hs','vs','visitor']].set_axis(['Tarih','Ev sahibi','Ev','Dep.','Deplasman'],axis=1),hide_index=True,use_container_width=True)
        if section=='Karşılıklı maçlar':
            show(df[df.h.isin(ids)&df.a.isin(ids)].head(n))
        elif section=='Sıralama':
            start=pd.Timestamp(day.year-int(day.month<7),7,1)
            st.caption(f'{start:%d.%m.%Y} itibarıyla arşivdeki maçlardan hesaplanan galibiyet yüzdesi sırası.')
            st.dataframe(k.standings(df[df.dt>=start]),hide_index=True,use_container_width=True)
        elif section=='Son maçlar':
            for name,f in zip(names,games):
                st.markdown('**'+name+'**')
                show(f)
        else:
            team=st.radio('Takım',names,horizontal=True,key='nba8team')
            i=names.index(team)
            with st.spinner('Oyuncu kayıtları okunuyor…'):
                z=roster(path,stamp,tuple(games[i].ml_id.tolist()),ids[i])
            if z.empty:st.info('Bu maçlar için süre alan oyuncu kaydı yok.')
            else:
                st.dataframe(z,hide_index=True,use_container_width=True)
                st.caption('Takımın seçilen son maçlarında süre alanlar. Değerler oynanan maç başınadır. Örnek, EFF hesaplanabilen maç sayısıdır. Bu liste güncel kadro veya sakatlık bilgisi içermez.')
    except (duckdb.Error,ValueError,KeyError,OSError) as exc:
        st.warning('Yerel arşiv okunamadı. Bülten kullanılabilir.')
        st.text(str(exc)[:350])
