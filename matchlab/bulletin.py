from datetime import datetime,timezone
import json,sqlite3,time
import pandas as pd
import markets as m
import api_sports_basketball as api
TR='Europe/Istanbul'
def fixtures(path,day,league):
    g=api.games(path)
    g['tr']=pd.to_datetime(g.start,format='mixed',utc=True).dt.tz_convert(TR)
    return g[(g.tr.dt.date==day)&((g.league_id==league) if league else True)].sort_values('tr')
def sync(path,key,day,league,limit=12,force=False,one=None,progress=lambda s:None):
    m.init(path)
    if not key.strip():return ['API-Sports anahtarını gir.']
    notes=[];left=None;spent=0
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE IF NOT EXISTS v4_requests(tag TEXT PRIMARY KEY, stamp REAL)')
        def call(endpoint,**params):
            nonlocal left,spent
            if spent>=limit or left==0:return 'dur'
            tag=json.dumps([endpoint,params],sort_keys=True)
            last=c.execute('SELECT stamp FROM v4_requests WHERE tag=?',(tag,)).fetchone()
            now=time.time()
            if not force and last and now-last[0]<(900 if endpoint=='games' else 21600):return 'önbellek'
            if spent:time.sleep(6.2)
            spent+=1
            data,rem=api.fetch(key,endpoint,**params)
            if str(rem).isdigit():left=int(rem)
            if endpoint=='games':
                n,errors=api.upsert_games(data,path)
                if errors:notes.append(f'{len(errors)} fikstür satırı okunamadı.')
            else:
                for item in data['response']:
                    if int((item.get('game') or {}).get('id') or item.get('game_id') or -1)!=params['game']:
                        raise ValueError('Oran yanıtındaki maç kimliği uyuşmadı.')
                n=api.store_odds(data,path)
            c.execute('INSERT OR REPLACE INTO v4_requests VALUES(?,?)',(tag,time.time()));c.commit()
            return n
        try:
            if one is None:
                progress('Fikstür kontrol ediliyor…')
                n=call('games',date=str(day),timezone=TR)
                notes.append(f'Fikstür · {n}')
            g=fixtures(path,day,league)
            if one is not None:g=g[g.game_id==one]
            g=g[(g.status=='NS')&(g.tr>pd.Timestamp.now(tz=TR))]
            latest=dict(c.execute('SELECT gid,MAX(t) FROM (SELECT game_id gid,observed t FROM basketball_api_odds UNION ALL SELECT gid,observed FROM csv_prices) GROUP BY gid'))
            g=g.assign(last=g.game_id.map(latest).fillna('')).sort_values(['last','tr'])
            count=empty=skip=0
            for row in g.itertuples():
                if spent>=limit or left==0:break
                if not force and row.last and pd.Timestamp(row.last)>pd.Timestamp.now(tz='UTC')-pd.Timedelta(hours=6):
                    skip+=1;continue
                if row.tr<=pd.Timestamp.now(tz=TR):continue
                progress(f'{row.home} – {row.away} · {spent+1}/{limit} istek')
                v=call('odds',game=int(row.game_id))
                if v=='önbellek':skip+=1
                elif v:count+=1
                else:empty+=1
            notes.append(f'{len(g)} yaklaşan maç · {count} yeni oran yanıtı · {empty} boş · {skip} önbellek · {len(g)-count-empty-skip} bekleyen')
        except Exception as e:notes.append('Sorgu durdu · '+str(e).replace(key.strip(),'***')[:240])
    notes.append(f'{spent} istek · son bildirilen kalan kota {left if left is not None else "bilinmiyor"}')
    return notes
def overview(g,raw):
    r=raw[raw.gid.isin(g.game_id)]
    r=r[r[m.COL[0]]==r.groupby('gid')[m.COL[0]].transform('max')]
    pairs=m.pairs(r);rows=[]
    for v in g.itertuples():
        x=pairs[pairs.gid==v.game_id]
        w=x[x.ID==2];tot=x[x.ID==4]
        def med(k):return round(float(w[k].median()),2) if len(w) else None
        lines=tot['Çizgi'].dropna()
        status={'NS':'Bekliyor','FT':'Bitti','AOT':'Uzatmada bitti','CANC':'İptal','POST':'Ertelendi'}.get(v.status,v.status)
        if v.status=='NS' and v.tr<=pd.Timestamp.now(tz=TR):status='Güncelle'
        rows.append({'Saat':v.tr.strftime('%H:%M'),'Ev sahibi':v.home,'Deplasman':v.away,'Durum':status,'Skor':f'{v.home_score:.0f}–{v.away_score:.0f}' if pd.notna(v.home_score) and pd.notna(v.away_score) else '—','Ev':med('Ev / Üst'),'Dep.':med('Dep. / Alt'),'Toplam aralığı':f'{lines.min():g} – {lines.max():g}' if len(lines) else '—','Kaynak':x.Kaynak.nunique()})
    return pd.DataFrame(rows)
