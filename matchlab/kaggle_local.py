from pathlib import Path
import duckdb
DB=Path(__file__).with_name('nba.duckdb')
FILES={'games':'Games','teams':'TeamStatistics','players':'PlayerStatistics','teams_ext':'TeamStatisticsExtended','players_ext':'PlayerStatisticsExtended'}
LABELS=['Maç','Takım','Oyuncu','Takım detay','Oyuncu detay']
def connect(path,ro=False):
    c=duckdb.connect(str(path),read_only=ro)
    c.execute("set threads=2")
    c.execute("set memory_limit='512MB'")
    c.execute("set preserve_insertion_order=false")
    return c

def ingest(folder,path=DB):
    files={p.name.lower():p for p in Path(folder).iterdir() if p.is_file()}
    if 'games.csv' not in files:
        raise ValueError('Games.csv bulunamadı. ZIP dosyasını çıkarıp CSV dosyalarının olduğu klasörü seç.')
    with connect(path) as c:
        c.execute('create table if not exists ml_files(tbl varchar primary key, stamp varchar, n bigint)')
        for table,name in FILES.items():
            f=files.get(name.lower()+'.csv')
            if not f:
                print(name,'bulunamadı. Varsa önceki kayıt korundu.')
                continue
            stamp=f'{f.resolve()}|{f.stat().st_size}|{f.stat().st_mtime_ns}'
            if c.execute('select n from ml_files where tbl=? and stamp=?',[table,stamp]).fetchone():
                print(name,'değişmedi, atlandı.')
                continue
            print(f'{name} ({f.stat().st_size/1e6:.1f} MB) okunuyor...')
            c.execute('begin')
            try:
                c.execute(f"""create or replace table {table} as select try_cast(gameId as bigint) ml_id, *
                    from read_csv(?,header=true,delim=',',quote='"',escape='"',all_varchar=true,parallel=false)""",[str(f)])
                if table=='games':
                    c.execute('select gameDateTimeEst,hometeamCity,hometeamName,awayteamCity,awayteamName,homeScore,awayScore,gameType from games limit 0')
                n,valid=c.execute(f'select count(*),count(ml_id) from {table}').fetchone()
                if not n or valid!=n: raise ValueError('Boş tablo veya geçersiz gameId')
                c.execute('insert or replace into ml_files values (?,?,?)',[table,stamp,n])
                c.execute('commit')
                print(name,n,'satır kaydedildi.')
            except Exception:
                c.execute('rollback')
                raise

def standings(df):
    import pandas as pd
    a=df.copy()
    for k in ['hs','vs']: a[k]=pd.to_numeric(a[k],errors='coerce')
    a=a.dropna(subset=['hs','vs'])
    a=a[a.hs!=a.vs]
    both=pd.concat([a[['host','hs','vs']],a[['visitor','vs','hs']].set_axis(['host','hs','vs'],axis=1)])
    both['G']=(both.hs>both.vs).astype(int)
    out=both.groupby('host').agg(O=('G','size'),G=('G','sum'),Attığı=('hs','mean'),Yediği=('vs','mean'))
    out['M']=out.O-out.G
    out['Galibiyet %']=100*out.G/out.O
    return out.sort_values('Galibiyet %',ascending=False).round(2).rename_axis('Takım').reset_index()

def view(path=DB):
    import streamlit as st
    import pandas as pd
    st.title('NBA · Yerel arşiv')
    st.caption('Kaggle • ABD Doğu saati • İnternetsiz çalışır. Günlük bülten ve oranlar ayrı tutulur.')
    if not path.exists():
        st.info('KAGGLE_AKTAR.bat dosyasını aç ve Games.csv bulunan klasörü seç.')
        return
    try: c=connect(path,True)
    except duckdb.Error:
        st.warning('Arşiv açılamadı. Aktarım tamamlanınca sayfayı yenile.')
        return
    with c:
        meta=dict(c.execute('select tbl,n from ml_files').fetchall())
        for col,key,label in zip(st.columns(5),FILES,LABELS):
            col.metric(label,format(meta[key],',').replace(',','.') if key in meta else '—')
        if 'games' not in meta:
            st.warning('Maç aktarımını yeniden çalıştır.')
            return
        date="try_cast(gameDateTimeEst as timestamp)"
        season=f"year({date})-if(month({date})<7,1,0)"
        years=[r[0] for r in c.execute(f'select distinct {season} y from games where {date} is not null order by y desc').fetchall()]
        if not years:
            st.warning('Tarih okunamadı.')
            return
        a,b,d=st.columns(3)
        y=a.selectbox('Dönem başlangıcı',years,format_func=lambda x:f'Tem {x} – Haz {x+1}')
        df=c.execute(f"""select ml_id, {date} dt, concat_ws(' ',hometeamCity,hometeamName) host,
            concat_ws(' ',awayteamCity,awayteamName) visitor,homeScore hs,awayScore vs,coalesce(gameType,'Belirsiz') kind
            from games where {season}=? order by dt desc""",[y]).df()
        kind=b.selectbox('Maç türü',sorted(df.kind.unique(),key=lambda k:k!='Regular Season'))
        df=df[df.kind==kind]
        team=d.selectbox('Takım',['Tümü']+sorted(set(df.host)|set(df.visitor)))
        with st.expander('Takım sıralaması · seçilen dönem ve maç türü'):
            st.caption('Arşivdeki tamamlanmış, eşit skorlu olmayan maçlar. Temmuz–haziran aralığı resmî sezonla farklılaşabilir. Sayılar maç başınadır.')
            st.dataframe(standings(df),hide_index=True,use_container_width=True)
        if team!='Tümü': df=df[(df.host==team)|(df.visitor==team)]
        titles={r.ml_id:f'{r.dt:%d.%m.%Y}  ·  {r.host}   {r.hs or "–"} : {r.vs or "–"}   {r.visitor}' for r in df.itertuples()}
        gid=st.selectbox(f'Maç seç · {len(titles)} karşılaşma',list(titles),format_func=titles.get)
        choices={LABELS[i]:t for i,t in enumerate(FILES) if t in meta and t!='games'}
        if not choices:
            st.info('Yalnızca maçlar var. Diğer CSV dosyalarını aynı klasöre koyup aktarımı yeniden çalıştır.')
            return
        label=st.radio('İstatistikler',sorted(choices,key=lambda s:s!='Oyuncu'),horizontal=True)
        table=choices[label]
        stats=c.execute(f'select * exclude(ml_id) from {table} where ml_id=? limit 100',[gid]).df()
        if stats.empty:
            st.info('Bu maç için seçilen tabloda kayıt yok.')
            return
        if table.startswith('players'):
            keys='points reboundsTotal assists steals blocks fieldGoalsAttempted fieldGoalsMade freeThrowsAttempted freeThrowsMade turnovers numMinutes'.split()
            if set(keys+['firstName','lastName','playerteamName'])<=set(stats):
                x=stats[keys].apply(pd.to_numeric,errors='coerce')
                eff=x.points+x.reboundsTotal+x.assists+x.steals+x.blocks-x.fieldGoalsAttempted+x.fieldGoalsMade-x.freeThrowsAttempted+x.freeThrowsMade-x.turnovers
                z=pd.DataFrame({'Takım':stats.playerteamName,'Oyuncu':stats.firstName.fillna('')+' '+stats.lastName.fillna(''),'Dakika':x.numMinutes,'Sayı':x.points,'Ribaund':x.reboundsTotal,'Asist':x.assists,'Top çalma':x.steals,'Blok':x.blocks,'Top kaybı':x.turnovers,'EFF':eff})
                st.dataframe(z[x.numMinutes>0].sort_values('EFF',ascending=False),hide_index=True,use_container_width=True)
                st.caption('EFF = sayı + ribaund + asist + top çalma + blok − kaçan şut − kaçan serbest atış − top kaybı. Eksik veri varsa boş bırakılır. Yalnızca süre alanlar gösterilir.')
        with st.expander('Kaynak tablosu · tüm sütunlar',expanded=table.startswith('teams')):
            st.dataframe(stats,hide_index=True,use_container_width=True)
        st.download_button('Seçili tabloyu indir',stats.to_csv(index=False).encode('utf-8-sig'),f'{table}_{gid}.csv')

if __name__=='__main__':
    from tkinter.filedialog import askdirectory
    folder=askdirectory(title='Beş CSV dosyasının bulunduğu klasörü seç')
    if not folder: raise SystemExit('Klasör seçilmedi.')
    ingest(folder)
