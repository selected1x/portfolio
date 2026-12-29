from analytics import *
import streamlit as st
import markets as m
def table(d):
    st.dataframe(d.round(2),hide_index=True,use_container_width=True)
def teams(prev,v,n):
    site=st.radio('Saha',['Tümü','İç saha','Deplasman'],horizontal=True)
    report=[f'{v.home} – {v.away}',f'{v.league} · {v.tr:%d.%m.%Y} · {site}']
    for col,tid,name in zip(st.columns(2),[v.home_id,v.away_id],[v.home,v.away]):
        with col:
            st.subheader(name)
            z=team(prev,tid,site).head(n)
            if z.empty:st.info('Bu filtrede geçmiş sonuç yok.');report.append(name+' için kayıt yok.');continue
            t=z.Toplam
            sd=f'{t.std():.1f}' if len(t)>1 else 'hesaplanamadı'
            msg=f"{name} son {len(z)} maçın {(z['Attı']>z.Yedi).sum()} tanesini kazandı. Maç başına {z['Attı'].mean():.1f} sayı attı, {z.Yedi.mean():.1f} sayı yedi. Toplam sayı ortalaması {t.mean():.1f}, medyanı {t.median():.1f}, standart sapması {sd}."
            report.append(msg);st.write(msg)
            if len(z)>1:st.line_chart(z.iloc[::-1].set_index('Tarih')[['Attı','Yedi']])
            table(z[['Tarih','Saha','Rakip','Attı','Yedi','Toplam']])
            per=periods(z)
            if len(per):table(per)
            with st.expander('Toplam sayı dağılımı'):
                table(t.value_counts().sort_index().rename_axis('Sayı').reset_index(name='Maç'))
    st.markdown('**İkili geçmiş**')
    h=team(prev,v.home_id)
    h=h[(h.home_id==v.away_id)|(h.away_id==v.away_id)].head(n)
    if h.empty:st.caption('Ortak maç bulunamadı.')
    else:table(h[['Tarih','Saha','Rakip','Attı','Yedi','Toplam']])
    report.append(f'Arşivde gösterilen ikili maç sayısı {len(h)}. Yalnız aynı ligde önceki günlere ait kayıtlar kullanıldı.')
    st.download_button('Takım raporunu indir','\n\n'.join(report).encode('utf-8-sig'),f'rapor_{v.game_id}.txt')
def players(prev,v,n,key):
    mode=st.radio('Oyuncu kapsamı',['Önceki maçlar']+(['Bu maç'] if v.status in api.FINAL else []),horizontal=True)
    targets=pd.DataFrame([v]) if mode=='Bu maç' else pd.concat([team(prev,i).head(n) for i in [v.home_id,v.away_id]]).drop_duplicates('game_id').sort_values('start',ascending=False)
    if targets.empty:st.info('Önce üstteki geçmiş günlerden sonuçları arşivle. Oyuncu istatistikleri tamamlanan maçlardan gelir.');return
    ids=targets.game_id.tolist()
    allowed={r.game_id:{r.home_id,r.away_id} for r in targets.itertuples()}
    d=boxes(ids);done=set(d.gid) if len(d) else set()
    missing=[int(i) for i in ids if i not in done]
    st.caption(f'{len(ids)} maçın {len(done)} tanesinde oyuncu kaydı var. Oynamayanlar ortalamalara katılmaz. Yaklaşan maçın kadrosu değişebilir.')
    refresh=st.checkbox('Kayıtlı maçları da yenile')
    batch=list(map(int,ids if refresh else missing))[:20]
    if batch and st.button(f'{len(batch)} maçın oyuncularını getir · 1 istek'):
        try:
            data,rem=api.fetch(key,PLAY,**({'id':batch[0]} if len(batch)==1 else {'ids':'-'.join(map(str,batch))}))
            count=save_box(data['response'],allowed)
            st.info(f'{count} oyuncu satırı işlendi. Kalan kota {rem}.')
            d=boxes(ids)
            if not count:st.warning('Eşleşen istatistik yok. Lig, plan veya veri biçimi etkileyebilir.')
        except Exception as e:st.warning(str(e))
    with st.expander('API-Sports oyuncu JSON dosyası aktar'):
        f=st.file_uploader('Maç oyuncu istatistikleri',type=['json','txt'])
        if f and st.button('Oyuncuları kaydet'):
            try:
                payload=api.parse_dashboard(f.getvalue().decode('utf-8-sig'))
                st.write(save_box(payload['response'],allowed),'satır işlendi.');d=boxes(ids)
            except Exception as e:st.warning(str(e))
    if d.empty:return
    d=d.merge(targets[['game_id','start','home','away','home_id']],left_on='gid',right_on='game_id')
    d['Rakip']=d.away.where(d.tid==d.home_id,d.home)
    d['Tarih']=pd.to_datetime(d.start,utc=True).dt.tz_convert(TR).dt.strftime('%Y-%m-%d')
    d=d[d.Dakika>0]
    teams={v.home_id:v.home,v.away_id:v.away}
    d=d[d.tid.isin(teams)].copy();d['Takım']=d.tid.map(teams)
    if d.empty:st.info('Süresi doğrulanmış oyuncu bulunamadı.');return
    agg=d.groupby(['Takım','pid','Oyuncu']).agg(Maç=('gid','size'),Dakika=('Dakika','mean'),Sayı=('Sayı','mean'),Ribaund=('Ribaund','mean'),Asist=('Asist','mean'),EFF=('EFF','mean'),Örnek=('EFF','count')).reset_index().sort_values('EFF',ascending=False)
    st.caption('Maç başına ortalamalar. Örnek, tüm EFF alanları bulunan maç sayısıdır. Eksik istatistikler sıfıra çevrilmez.')
    table(agg.drop(columns='pid'))
    st.download_button('Oyuncu kayıtlarını indir',d.to_csv(index=False).encode('utf-8-sig'),f'oyuncular_{v.game_id}.csv')
    labels={i:f'{r.Oyuncu} · {r.Takım}' for i,r in agg.iterrows()}
    sel=agg.loc[st.selectbox('Oyuncu',list(labels),format_func=labels.get)]
    z=d[(d.pid==sel.pid)&(d['Takım']==sel['Takım'])].sort_values('start')
    table(z[['Tarih','Rakip','Dakika','Sayı','Ribaund','Asist','Çalma','Blok','Kayıp','Faul','FGM','FGA','FTM','FTA','3PM','EFF','EFF/36','TS %']])
    st.markdown('**Verimlilik testi**')
    st.caption('EFF = sayı + ribaund + asist + top çalma + blok − kaçan saha atışı − kaçan serbest atış − top kaybı. EFF/36, 36 dakikaya ölçekler. TS %, gerçek şut yüzdesidir.')
    t=test_eff(z)
    if len(t)>1:st.line_chart(t.set_index('Tarih')[['EFF','Önceki 5']])
    err=t['Mutlak hata'].dropna()
    if len(err):
        st.write(f'Önceki 5 geçerli maçın EFF ortalaması, sonraki {len(err)} maçta gerçekleşen EFF değerinden ortalama {err.mean():.2f} puan saptı.')
        table(t[['Tarih','EFF','Önceki 5','Mutlak hata']].dropna())
    else:st.info(f'Test için en az 6 tam EFF kaydı gerekiyor. Bu seçimde {len(t)} mevcut.')
def standings(prev,v,key):
    init();tag=f'{v.league_id}:{v.season}'
    st.subheader(f'{v.league} · {v.season}')
    if st.button('Sağlayıcı sıralamasını getir · 1 istek'):
        try:
            data,rem=api.fetch(key,'standings',league=int(v.league_id),season=str(v.season))
            if official(data['response']).empty:st.info('Sağlayıcı tablo döndürmedi.')
            else:
                with sqlite3.connect(DB) as c:c.execute('INSERT OR REPLACE INTO v5_tables VALUES(?,?,?)',(tag,time.time(),json.dumps(data['response'])))
                st.caption(f'Kalan kota {rem}')
        except Exception as e:st.warning(str(e))
    with sqlite3.connect(DB) as c:row=c.execute('SELECT stamp,raw FROM v5_tables WHERE tag=?',(tag,)).fetchone()
    if row:
        st.caption(f"Sağlayıcı tablosu · {pd.Timestamp(row[0],unit='s',tz='UTC').tz_convert(TR):%d.%m.%Y %H:%M} tarihinde alındı. Seçilen maçtan sonraki sonuçları içerebilir.")
        x=official(json.loads(row[1]));tabs=list(x.groupby(['Etap','Grup']))
        i=st.selectbox('Etap ve grup',range(len(tabs)),format_func=lambda i:' / '.join(tabs[i][0]))
        table(tabs[i][1].drop(columns=['Etap','Grup']))
    z=prev[prev.season==v.season]
    st.markdown('**Arşivdeki galibiyet sıralaması**')
    st.caption(f'Seçili günden önceki {len(z)} sezon maçı. Eksik takımlar olabilir. Galibiyet yüzdesi ve averaj kullanılır. Etaplar birlikte değerlendirilir.')
    if len(z):table(ranking(z))
def moves(raw,v):
    q=m.pairs(raw[raw.gid==v.game_id])
    q=q[q.ts<v.tr] if len(q) else q
    if q.empty:st.caption('Maç öncesi fiyat yok.');return
    q=q[q.ID.isin([2,3,4])]
    if q.empty:return
    mid=st.selectbox('Değişimi izle',sorted(q.ID.unique()),format_func=lambda i:m.TYPES[i][0])
    q=q[q.ID==mid]
    if mid!=2:
        line=st.selectbox('Sabit çizgi',sorted(q['Çizgi'].unique()))
        q=q[q['Çizgi']==line]
    col=st.radio('Seçenek',['Ev','Dep.'] if mid!=4 else ['Üst','Alt'],horizontal=True)
    q['Saat']=q.ts.dt.tz_convert(TR).dt.strftime('%Y-%m-%d %H:%M:%S')
    wide=q.pivot_table(index='Saat',columns='Kaynak',values='Ev / Üst' if col in ('Ev','Üst') else 'Dep. / Alt',aggfunc='last')
    st.dataframe(wide)
    if len(wide)>1:st.line_chart(wide)
    else:st.caption('Değişim için aynı çizgide ikinci bir maç öncesi kaydı gerekli.')
def results(g,raw):
    hist=g[g.status.isin(api.FINAL)].dropna(subset=['home_score','away_score'])
    q=m.pairs(raw[(raw['Piyasa ID']==2)&raw.gid.isin(hist.game_id)])
    if q.empty:st.caption('Tamamlanmış maçla eşleşen çift yönlü fiyat yok.');return
    x=q.merge(hist,left_on='gid',right_on='game_id')
    x=x[x.ts<pd.to_datetime(x.start,utc=True)].sort_values('ts').drop_duplicates(['gid','Kaynak'],keep='last')
    if x.empty:st.caption('Maç öncesi alınmış ve sonuçla eşleşen oran yok.');return
    x['Kazanan']=x.home.where(x.home_score>x.away_score,x.away).where(x.home_score!=x.away_score,'Eşit')
    table(x[['gid','home','away','Kaynak','Ev / Üst','Dep. / Alt','home_score','away_score','Kazanan']].rename(columns={'gid':'ID','home':'Ev','away':'Dep.','Ev / Üst':'Ev oranı','Dep. / Alt':'Dep. oranı','home_score':'Ev sayı','away_score':'Dep. sayı'}))
def backfill(day,key):
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from datetime import datetime
    with st.expander('Geçmiş sonuçları tamamla'):
        st.caption('Dünden geriye giderek tarih bazında tüm liglerin skorlarını ve bekleyen maçları günceller. Eski oranlar maç ID üzerinden sonuçlarla eşleşir. Bu işlem oyuncu veya geçmiş oran sorgusu yapmaz.')
        days=st.selectbox('Gün sayısı',[1,3,7,14,30],index=1)
        end=st.date_input('Son gün',min(day-timedelta(days=1),datetime.now(ZoneInfo(TR)).date()-timedelta(days=1)))
        if st.button(f'Sonuçları güncelle · en fazla {days} istek'):
            box=st.empty();n=bad=0;rem='?'
            for j in range(days):
                date=end-timedelta(days=j);box.info(f'{j+1}/{days} · {date}')
                try:
                    if j:time.sleep(6.2)
                    payload,rem=api.fetch(key,'games',date=str(date),timezone=TR)
                    count,errors=api.upsert_games(payload,DB);n+=count;bad+=len(errors)
                    if str(rem)=='0':break
                except Exception as e:st.warning(str(e));break
            box.info(f'{n} maç işlendi · {bad} eksik kayıt · kalan kota {rem}')
