"""Public Kaggle snapshot, or local CSVs. Never write to the active database."""
import os, shutil, tempfile
from pathlib import Path
from datetime import date
import requests
import kaggle_local as k
import streamlit as st

SLUG='eoinamoore/historical-nba-data-and-player-box-scores'
BASE='https://www.kaggle.com/api/v1/datasets/'
AUTO=k.DB.with_name('otomatik9.txt')
FIELDS='points reboundsTotal assists steals blocks fieldGoalsAttempted fieldGoalsMade freeThrowsAttempted freeThrowsMade turnovers numMinutes'.split()
def info(db):
    with k.connect(db,True) as c:
        counts=dict(c.execute('select tbl,n from ml_files').fetchall())
        latest=c.execute("select max(try_cast(gameDateTimeEst as date)) from games where gameType='Regular Season' and try_cast(homeScore as int)<>try_cast(awayScore as int)").fetchone()[0]
        ver=c.execute("select version from release9").fetchone()[0] if c.execute("select count(*) from information_schema.tables where table_name='release9'").fetchone()[0] else 0
        return counts,latest,ver

def online():
    r=requests.get(BASE+'view/'+SLUG,timeout=(7,20))
    r.raise_for_status()
    data=r.json()
    return int(data.get('currentVersionNumber') or data.get('current_version_number') or data['versionNumber'])

def fetch(tmp,version,msg):
    if shutil.disk_usage(tmp).free < 3*2**30+k.DB.stat().st_size:
        raise ValueError('En az 3 GB ve önceki arşiv boyutu kadar boş alan gerekiyor.')
    for i,name in enumerate(k.FILES.values(),1):
        fname=name+'.csv'
        msg(f'{i}/5 · {fname} indiriliyor…')
        with requests.get(BASE+'download/'+SLUG+'/'+fname,params={'datasetVersionNumber':version},stream=True,timeout=(15,100)) as r:
            r.raise_for_status()
            expected=int(r.headers.get('Content-Length') or 0)
            with (tmp/fname).open('wb') as out:
                for block in r.iter_content(2**20):
                    if not out.tell() and b'gameid' not in block[:2048].lower():
                        raise ValueError(fname+' geçerli CSV olarak gelmedi.')
                    out.write(block)
                    if out.tell()>5*2**30:raise ValueError('Dosya çok büyük.')
                    if out.tell()%(16*2**20)==0:msg(f'{i}/5 · {name} · {out.tell()//2**20} MB')
                if expected and not r.headers.get('Content-Encoding') and expected!=out.tell():
                    raise ValueError('Eksik indirme: '+fname)
    return tmp

def refresh(folder=None,msg=print,db=k.DB):
    stamp=db.stat().st_mtime_ns
    old,last,prev=info(db)
    version=0 if folder else online()
    if version and version<=prev:return f'Yeni sürüm yok · {prev}'
    with tempfile.TemporaryDirectory(dir=db.parent) as d:
        tmp=Path(d)
        source=Path(folder.strip().strip('"')) if folder else fetch(tmp,version,msg)
        names={f.name.lower() for f in source.iterdir() if f.is_file()}
        for name in k.FILES.values():
            if name.lower()+'.csv' not in names:raise ValueError(name+'.csv bulunamadı.')
        msg('Beş CSV ayrı bir arşive aktarılıyor. Büyük dosyalarda birkaç dakika sürebilir.')
        candidate=tmp/'next.duckdb'
        k.ingest(source,candidate)
        counts,latest,_=info(candidate)
        if not latest or (last and latest<last) or any(counts.get(t,0)<n for t,n in old.items()):
            raise ValueError('Tarih veya kayıt sayısı geriledi. Mevcut arşiv korundu.')
        msg('Tablolar ve maç kimlikleri doğrulanıyor…')
        with k.connect(candidate) as c:
            c.execute('select personId,playerteamId,firstName,lastName,'+','.join(FIELDS)+' from players limit 0')
            c.execute('select teamId,threePointersMade,reboundsOffensive,fieldGoalsMade,fieldGoalsAttempted,freeThrowsAttempted,turnovers from teams limit 0')
            c.execute("select hometeamId,awayteamId from games limit 0")
            if c.execute('select count(*)-count(distinct ml_id) from games').fetchone()[0]:raise ValueError('Tekrarlanan maç kimliği.')
            for t in ['players','teams','players_ext','teams_ext']:
                if not c.execute(f'select 1 from {t} join games using(ml_id) limit 1').fetchone():raise ValueError(t+' eşleşmedi.')
            c.execute('create table release9 as select ? as version',[version])
            c.execute('checkpoint')
        if db.stat().st_mtime_ns!=stamp or Path(str(db)+'.wal').exists():raise ValueError('Arşiv kullanımda veya değişti.')
        backup=tmp/'backup'
        shutil.copyfile(db,backup)
        os.replace(backup,db.with_name('nba_onceki.duckdb'))
        os.replace(candidate,db)
    return f'Arşiv yenilendi · {counts["games"]:,} maç · son normal sezon kaydı {latest:%d.%m.%Y}'

def run(folder=None):
    box=st.empty()
    try:
        with st.spinner('Arşiv kontrol ediliyor…'):
            result=refresh(folder,box.info)
        box.success(result)
        return True
    except Exception as e:
        box.warning(f'Güncelleme tamamlanamadı ({type(e).__name__}). Kaggle erişimini, boş alanı ve dosyaları kontrol et. Yerel klasör seçeneğini de kullanabilirsin.')
        if isinstance(e,(ValueError,FileNotFoundError)) and not isinstance(e,requests.RequestException):st.caption(str(e)[:220])
        return False

def startup():
    if AUTO.exists() and k.DB.exists() and 'checked9' not in st.session_state:
        st.session_state.checked9=True
        if AUTO.read_text().strip()!=str(date.today()):
            if run():AUTO.write_text(str(date.today()))

def page():
    st.title('NBA arşivini güncelle')
    st.write('Günlük bülten API-Sports üzerinden ayrı güncellenir. Bu ekran yalnızca Kaggle arşivini yeniler.')
    st.link_button('Kaggle veri sayfası','https://www.kaggle.com/datasets/'+SLUG)
    auto=st.toggle('Uygulama açıldığında günde bir kez kontrol et ve yeni sürümü indir',value=AUTO.exists())
    if auto and not AUTO.exists(): AUTO.write_text('')
    if not auto:AUTO.unlink(missing_ok=True)
    st.info('İlk eşitlemede beş CSV indirilir (yaklaşık 940 MB). Sonrasında yalnız sürüm artarsa yeniden indirilir. Birkaç GB boş alan gerekebilir. Önceki kopya nba_onceki.duckdb olarak saklanır.')
    if st.button('Şimdi kontrol et ve güncelle',type='primary'):
        if run() and auto:AUTO.write_text(str(date.today()))
    with st.expander('İndirdiğim beş CSV dosyasını kullan'):
        folder=st.text_input('Windows klasör yolunu yapıştır')
        if st.button('Klasörden güncelle',disabled=not folder.strip()):run(folder)
    counts,latest,ver=info(k.DB)
    st.metric('Arşivdeki maç',f'{counts["games"]:,}')
    st.write(f'Son normal sezon sonucu · {latest}  |  Kaggle sürümü · {ver or "Yerel aktarım"}')
