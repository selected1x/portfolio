import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
import intelligence12 as core
from pathlib import Path
import json
ROOT=Path(__file__).parent
@st.cache_data(ttl=60)
def archive():return core.api_archive()
@st.cache_data(max_entries=2)
def box(stamp):return core.players()
def player_data():return box((ROOT/'box_scores.csv').stat().st_mtime_ns)
def hero(title,desc):
    st.title(title);st.caption(desc)
def export(d,key):st.download_button('CSV indir',d.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key=key)
def quarter_panel(g,home,away,cutoff,key='q12'):
    st.caption('HESAPLANMIŞ • API-Sports yerel NBA arşivi • FT/AOT • seçilen maçtan önceki kayıtlar. Uzatma hariç.')
    a,b,c=st.columns(3);n=a.selectbox('Örneklem',[5,10,15,20,30,50,100,'Tümü'],index=3,key=key+'n');venue=b.selectbox('Saha',['Tümü','Ev','Deplasman'],key=key+'v');h2h=c.checkbox('Yalnız karşılıklı maçlar',key=key+'h')
    all=[]
    for team,opp in [(home,away),(away,home)]:
        d=core.quarters(g,team,cutoff,None if n=='Tümü' else n,venue,opp if h2h else None)
        count=len(d)//4
        st.write(f"{team}: {count} geçerli maç" + (f" / {n} istenen" if n!='Tümü' else ""))
        if n!='Tümü' and count<n:st.warning(f"{team}: arşivde yeterli tam periyot kaydı yok.")
        if not d.empty:all.append(d.assign(team=team))
    if not all:st.info('Bu filtrelerde geçmiş periyot verisi yok. Eksik skorlar sıfır sayılmaz.');return
    d=pd.concat(all);s=pd.concat([core.quarter_summary(x).assign(team=t) for t,x in d.groupby('team')]);st.plotly_chart(px.bar(s,x='quarter',y='scored',color='team',barmode='group',error_y='sd',labels={'scored':'Ortalama sayı','quarter':'Periyot'}),use_container_width=True)
    st.caption('Hata çubukları örneklem standart sapmasıdır; tahmin veya güven aralığı değildir.')
    st.dataframe(s.round(2).rename(columns={'quarter':'Çeyrek','n':'Maç sayısı','scored':'Attığı','allowed':'Yediği','margin':'Fark','win_pct':'Kazanma %','sd':'Standart sapma','median':'Medyan','minimum':'En az','maximum':'En çok','team':'Takım'}),hide_index=True);st.plotly_chart(px.box(d,x='quarter',y='scored',color='team'),use_container_width=True)
    st.caption(f'Kapsam: {d.date.min()} – {d.date.max()} • n: periyot başına geçerli kayıt sayısı. win_pct: beraberlikler galibiyet sayılmaz.');export(s,key+'csv')
def quarter_page():
    hero('Quarter Intelligence','Gerçek geçmiş periyotlardan dağılım, istikrar ve saha etkisi.')
    import api_sports_basketball as api
    with st.expander('Geçmiş NBA periyotlarını arşive ekle'):
        st.caption('API-Sports sezon sorgusu; erişim planına bağlıdır. Mevcut kayıtlar korunur, dönen maçlar güncellenir.')
        token=st.text_input('API anahtarı',type='password',key='quarter_api_key')
        season=st.text_input('Sezon (API biçimi)',value='2026-2027',key='quarter_season')
        if st.button('Sezon maçlarını getir',key='quarter_fetch'):
            try:
                with st.spinner('Sezon verisi alınıyor…'):
                    payload,remaining=api.fetch(token,'games',league=12,season=season.strip())
                    count,errors=api.upsert_games(payload,ROOT/'multisport.sqlite')
                    archive.clear()
                st.success(f'{count} kayıt işlendi; {len(errors)} geçersiz kayıt. Kalan kota: {remaining}')
            except Exception as e:st.error(str(e).replace(token,'[gizlendi]') if token else str(e))
    g=archive()
    if g.empty:st.info('Yerel API arşivi bulunamadı. Basketbol bülteninden veri çek.');return
    g=g[g.league_id==12];names=sorted(set(g.home.dropna())|set(g.away.dropna()))
    if len(names)<2:st.info('Yeterli NBA takımı yok.');return
    a,b,c=st.columns(3);h=a.selectbox('Takım A',names);v=b.selectbox('Takım B',[x for x in names if x!=h]);day=c.date_input('Kesim tarihi (UTC, hariç)',date.today());quarter_panel(g,h,v,day)
def atlas():
    hero('Player Atlas','GERÇEK ARŞİV • Yerel box_scores.csv • ESPN / SportsDataverse hoopR')
    d=player_data();st.caption(f'{d.game_date.min():%d.%m.%Y} – {d.game_date.max():%d.%m.%Y} · yalnız süre alan oyuncular')
    team=st.multiselect('Takım',sorted(d.team.unique()));venue=st.selectbox('Saha',['Tümü','home','away']);n=st.slider('En az maç',1,50,5)
    if team:d=d[d.team.isin(team)]
    if venue!='Tümü':d=d[d.home_away==venue]
    s=core.player_summary(d);s=s[s.n>=n];st.dataframe(s.sort_values('PPG',ascending=False).round(2),hide_index=True);export(s,'atlas12')
    names=dict(zip(s.player_id,s.player));ids=st.multiselect('Karşılaştır',list(names),format_func=names.get,max_selections=4)
    if ids:
        x=d[d.player_id.isin(ids)].sort_values('game_date');st.plotly_chart(px.line(x,x='game_date',y='pts',color='player',markers=True),use_container_width=True);st.plotly_chart(px.scatter(s[s.player_id.isin(ids)],x='TS',y='PTS36',size='n',color='player'),use_container_width=True)
    st.caption('TS ve eFG toplam denemeler üzerinden hesaplanır; PTS36 dakika başına ölçeklemedir, rol veya rakip gücünü düzeltmez.')
def research():
    hero('Research Studio','Keşifsel istatistik • korelasyon nedensellik değildir.')
    d=player_data();cols=['pts','minutes','fga','fg3a','fta','trb','ast','tov','TS','eFG','EFF'];a,b=st.columns(2);x=a.selectbox('X',cols);y=b.selectbox('Y',cols,index=1);f=d[[x,y]].dropna() if x!=y else pd.DataFrame()
    if f.empty:st.info('İki farklı değişken seç.');return
    st.metric('Pearson r',f'{f.corr().iloc[0,1]:.3f}');st.caption(f'n={len(f)} oyuncu-maç satırı; aynı oyuncular tekrarlanır, bağımsız örneklem varsayımı yapılmaz.');st.plotly_chart(px.scatter(f.sample(min(4000,len(f)),random_state=12),x=x,y=y,opacity=.35),use_container_width=True);st.plotly_chart(go.Figure(go.Heatmap(z=d[cols].corr().values,x=cols,y=cols,zmin=-1,zmax=1,colorscale='RdBu')),use_container_width=True);export(f,'research12')
def simulation():
    hero('Simulation Lab','EĞİTSEL SİMÜLASYON • gerçek maç tahmini değildir.')
    a,b,c=st.columns(3);p2=a.slider('2 sayı isabet %',0,100,52)/100;p3=b.slider('3 sayı isabet %',0,100,36)/100;n=c.slider('Şut sayısı',10,120,80);share=st.slider('Üçlük deneme payı %',0,100,40)/100;n3=round(n*share);rng=np.random.default_rng(12);z=2*rng.binomial(n-n3,p2,5000)+3*rng.binomial(n3,p3,5000);st.metric('Beklenen sayı',f'{2*(n-n3)*p2+3*n3*p3:.1f}');st.write('Simülasyon %90 merkezi aralık:',np.quantile(z,[.05,.95]));st.plotly_chart(px.histogram(x=z,labels={'x':'Sayı'}),use_container_width=True);st.caption('5000 bağımsız binom deneyi; serbest atış, ribaund, savunma ve şut bağımlılığı yok.')
def model():
    hero('Model Lab','Kronolojik Elo testi • yalnız tarihsel normal sezon maçları')
    import kaggle_local as k
    from nba8 import history
    if not k.DB.exists():st.info('nba.duckdb gerekli.');return
    d=history(str(k.DB),k.DB.stat().st_mtime_ns,date.today()).drop_duplicates('ml_id',keep=False);d=d.dropna(subset=['h','a','dt','hs','vs']);d=d[d.hs!=d.vs];r=core.elo(d)
    if len(r)<100:st.info('Yeterli maç yok.');return
    r=r.iloc[100:].copy();p=r.p.clip(1e-9,1-1e-9);st.metric('Brier',f'{((p-r.y)**2).mean():.4f}');st.metric('Log loss',f'{-(r.y*np.log(p)+(1-r.y)*np.log(1-p)).mean():.4f}');st.caption(f'n={len(r)}; ilk 100 maç ısınma, aynı gün sonuçları toplu güncellenir; K=20, ev avantajı 65 sabit.');r['bin']=pd.cut(p,np.linspace(0,1,11));z=r.groupby('bin',observed=True).agg(p=('p','mean'),y=('y','mean'),n=('y','size'));st.plotly_chart(px.scatter(z,x='p',y='y',size='n'),use_container_width=True);st.write('Sabit %50 referans Brier: 0.25');export(r.drop(columns='bin'),'elo12')
def tactics():
    hero('Taktik Lab','EĞİTSEL • gerçek takip verisi değildir.')
    import streamlit.components.v1 as components
    components.html('''<div style="color:#ddd;font:16px sans-serif"><svg viewBox="0 0 500 280" width="100%" style="max-width:700px;background:#15282c;border-radius:15px"><rect x="10" y="10" width="480" height="260" fill="none" stroke="white"/><rect x="180" y="10" width="140" height="100" fill="none" stroke="white"/><circle cx="250" cy="25" r="9" fill="none" stroke="orange"/><path d="M90 10 Q250 390 410 10" fill="none" stroke="white"/><g id="p"></g></svg><p id="note"></p><button onclick="run=true">Oynat</button> <button onclick="run=false">Duraklat</button> <button onclick="run=false;t=Math.max(0,t-1);draw()">Geri</button> <button onclick="run=false;t=Math.min(3,t+1);draw()">İleri</button> Hız <select id="speed"><option value="1">1x</option><option value="2">2x</option><option value="0.5">0.5x</option></select></div><script>let t=0,run=false;const frames=[[[130,220],[230,170],[145,190],[250,130]],[[200,190],[230,170],[195,160],[250,130]],[[285,145],[230,100],[220,170],[275,110]],[[285,145],[250,45],[260,135],[290,90]]];const notes=['Top yönlendirici perdeye yaklaşır.','Uzun oyuncu perde kurar.','Top yönlendirici perdeyi kullanır; uzun potaya devrilir.','Pas seçeneği oluşur; savunmanın tepkisi sonucu belirler.'];function draw(){let i=Math.min(3,Math.floor(t)),j=Math.min(3,i+1),f=t-i;document.getElementById('p').innerHTML=frames[i].map((p,k)=>`<circle cx="${p[0]+(frames[j][k][0]-p[0])*f}" cy="${p[1]+(frames[j][k][1]-p[1])*f}" r="14" fill="${k<2?'#29c7b0':'#e87965'}"/><text x="${p[0]+(frames[j][k][0]-p[0])*f}" y="${p[1]+(frames[j][k][1]-p[1])*f+4}" text-anchor="middle" fill="black">${k+1}</text>`).join('');document.getElementById('note').textContent=notes[i]}setInterval(()=>{if(run){t+=.025*Number(document.getElementById('speed').value);if(t>=3){t=3;run=false}draw()}},40);draw()</script>''',height=520)
def workspace():
    hero('Kişisel çalışma alanı','Notların yerel JSON dosyasında saklanır.')
    p=ROOT/'matchlab12_notes.json';old=json.loads(p.read_text(encoding='utf8')) if p.exists() else {};note=st.text_area('Araştırma notları',old.get('note',''),height=250);fav=st.text_input('Favori takımlar',old.get('fav',''))
    if st.button('Kaydet'):
        tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps({'note':note,'fav':fav},ensure_ascii=False),encoding='utf8');tmp.replace(p);st.success('Kaydedildi.')
