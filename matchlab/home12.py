import os,re
import experience11 as ux
import pro11
import ultimate12 as u12
import living_ui as living
import premium_ui as premium
import connected as cn
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd
from sports_core import DB,load
from bulletin import sync,fixtures,overview,TR
import markets as m
import api_sports_basketball as api
from lab import details
from app_multisport import research,show_import,api_page,LABELS,SPORTS,HERE

def run_update(day,league,budget,force,gid=None):
    box=st.empty()
    out=sync(DB,st.session_state['bbkey'],day,league,budget,force,gid,box.info)
    st.session_state['note']=out
    st.rerun()
import studio as studio
from archive26 import view
def main():
    st.set_page_config(page_title='MatchLab V12',layout='wide')
    st.markdown(ux.CSS,unsafe_allow_html=True)
    st.markdown(premium.CSS,unsafe_allow_html=True)
    st.sidebar.title('MATCHLAB / ULTIMATE')
    groups={'BASKETBOL':['Ana merkez','Basketbol bülteni','Oyuncu profilleri','Takım profilleri','NBA keşif'],'KEŞİF':['Momentum duvarı','Veri hikâyeleri','Oyuncu atlası','NBA arşivi · 2025–26','Periyot laboratuvarı'],'ÖĞREN VE ARAŞTIR':['MatchLab Akademi','Taktik laboratuvarı','Araştırma stüdyosu','Simülasyon laboratuvarı','Model laboratuvarı'],'KİŞİSEL ALAN':['Kişisel alan'],'SİSTEM':['Veri merkezi','Arşivi güncelle','Kaggle NBA','Arşiv ve aktarım','Diğer sporlar ve kaynaklar']}
    if 'nav12' not in st.session_state:st.session_state['nav12']='Ana merkez'
    for group,items in groups.items():
        with st.sidebar.expander(group,expanded=st.session_state['nav12'] in items):
            for item in items:st.button(item,key='navpremium'+item,on_click=premium.go,args=(item,),use_container_width=True,type='primary' if st.session_state['nav12']==item else 'secondary')
    page=st.session_state['nav12']
    cn.nav()
    st.sidebar.text_input('Bülten · API-Sports anahtarı',type='password',key='bbkey',value=os.getenv('API_SPORTS_BASKETBALL_KEY',''))
    st.sidebar.caption('Bülten için bir kez gir. Anahtar diske kaydedilmez.')
    if page=='Bağlantılı profil':cn.profile();return
    if page=='Karşılaştırma':cn.compare();return
    routes={'Oyuncu profilleri':premium.profiles,'Takım profilleri':premium.teams,'Veri hikâyeleri':premium.story,'Momentum duvarı':living.momentum,'Periyot laboratuvarı':u12.quarter_page,'Oyuncu atlası':u12.atlas,'Araştırma stüdyosu':u12.research,'Simülasyon laboratuvarı':u12.simulation,'Model laboratuvarı':u12.model,'Taktik laboratuvarı':u12.tactics,'Kişisel alan':u12.workspace}
    if page in routes:
        try: routes[page]()
        except Exception as exc: st.warning(f'Bu çalışma alanı açılamadı: {exc}')
        return
    if page=='Ana merkez':
        premium.dashboard()
        return
    if page=='NBA keşif':
        try:pro11.explorer()
        except Exception as exc:st.warning(f'Arşiv analizi tamamlanamadı: {exc}')
        return
    if page=='Veri merkezi':pro11.data_status();return
    if page=='MatchLab Akademi':
        ux.academy();return
    import update9
    if page=='Arşivi güncelle':
        update9.page()
        return
    update9.startup()
    if page=='Kaggle NBA':
        import kaggle_local
        kaggle_local.view()
        return
    if page=='NBA arşivi · 2025–26':view();return
    if page=='Arşiv ve aktarım':
        section=st.radio('İşlem',['Maç arşivi','V2–V4 oran CSV','Genel dosya','Sezon ve API araçları'],horizontal=True)
        if section=='Maç arşivi':
            ar=api.games(DB).drop(columns='raw_json')
            st.write(f'{len(ar)} benzersiz basketbol maçı')
            st.dataframe(ar,hide_index=True);st.download_button('Maçları indir',ar.to_csv(index=False).encode('utf-8-sig'),'maclar.csv')
            data=load();st.download_button('Tüm sporların analiz satırlarını indir',data.to_csv(index=False).encode('utf-8-sig'),'arsiv.csv')
        elif section=='V2–V4 oran CSV':
            f=st.file_uploader('Ham oran CSV’si',type=['csv'])
            if f:
                match=re.search(r'odds_(\d+)',f.name)
                gid=st.number_input('Maç ID',1,value=int(match[1]) if match else 1)
                if st.button('İçe aktar'):
                    try:st.success(f'{m.save_csv(DB,gid,pd.read_csv(f))} yeni satır')
                    except Exception as e:st.error(str(e))
        elif section=='Genel dosya':show_import()
        else:api_page()
        return
    if page=='Diğer sporlar ve kaynaklar':
        sport=st.selectbox('Spor',SPORTS,format_func=LABELS.get)
        with st.expander('Kaynak rehberi'):st.dataframe(pd.read_csv(HERE/'sources.csv'))
        research(load(),sport);return
    ux.hero('Basketbol merkezi','Günlük fikstür, tarihsel form ve maç analizi tek çalışma alanında.')
    today=datetime.now(ZoneInfo(TR)).date()
    a,b,c=st.columns([2,2,3])
    when=a.radio('Gün',['Bugün','Yarın','Tarih seç'],horizontal=True)
    day=a.date_input('Tarih',today) if when=='Tarih seç' else today+timedelta(days=int(when=='Yarın'))
    key=st.session_state["bbkey"]
    studio.backfill(day,key)
    allg=api.games(DB)
    leagues={12:'NBA',0:'Tüm ligler'}
    for row in allg.itertuples():
        if row.league_id!=12:leagues[row.league_id]=f'{row.country} / {row.league}'
    league=b.selectbox('Lig',list(leagues),format_func=leagues.get)
    with st.sidebar.expander('İstek ayarları'):
        budget=st.number_input('Güncelleme başına istek sınırı',1,50,12)
        force=st.checkbox('Önbelleği atla')
        st.caption('Fikstür 15 dakika, oranlar 6 saat saklanır. Fikstür için en fazla 1, her yaklaşan maç için en fazla 1 istek. Eksik kayıtlar öncelikli.')
    c.caption(f"{day:%d.%m.%Y} · İstanbul · en fazla {budget} istek")
    if c.button('Fikstür ve oranları güncelle',type='primary',use_container_width=True):run_update(day,league,budget,force)
    if 'note' in st.session_state:
        notes=st.session_state.pop('note')
        for note in notes:
            if 'durdu' in note or 'anahtarını' in note:st.warning(note)
            else:st.caption(note)
    g=fixtures(DB,day,league)
    if g.empty:
        st.info('Bu tarih ve lig için kayıt yok. Solda anahtarını girip güncelle. Diğer ligleri ilk kez listelemek için Tüm ligler seçip istek sınırını 1 yapabilirsin.');return
    raw=m.read(DB)
    data=overview(g,raw)
    for col,title,num in zip(st.columns(3),['Maç','Başlamamış','Oranı eşleşen'],[len(g),sum((g.status=='NS')&(g.tr>pd.Timestamp.now(tz=TR))),sum(data.Kaynak>0)]):col.metric(title,int(num))
    display=data.copy()
    for col in ['Ev','Dep.']:
        display[col]=display[col].map(lambda x:f'{x:.2f}' if pd.notna(x) else '—')
    st.dataframe(display,hide_index=True,use_container_width=True)
    st.download_button('Bülteni indir',display.to_csv(index=False).encode('utf-8-sig'),f'Bulten_{day}.csv')
    st.caption('Ev ve Dep. son kayıttaki iki sonuçlu oranların medyanı. Toplam aralığı mevcut alt/üst çizgilerini gösterir. Çizgi olmayan yerde — görünür.')
    labels={r.game_id:f'{r.tr:%H:%M} · {r.home} – {r.away}' for r in g.itertuples()}
    upcoming=g[(g.status=='NS')&(g.tr>pd.Timestamp.now(tz=TR))]
    first=upcoming.game_id.iloc[0] if len(upcoming) else g.game_id.iloc[0]
    chosen=st.session_state.pop('premium_game',first)
    gid=st.selectbox('Maç seç',list(labels),index=list(labels).index(chosen if chosen in labels else first),format_func=labels.get)
    v=g[g.game_id==gid].iloc[0]
    if v.status=='NS' and v.tr>pd.Timestamp.now(tz=TR):
        if st.button('Yalnız bu maçın oranlarını kontrol et · en fazla 1 istek'):run_update(day,league,1,force,gid)
    st.subheader(f"{v.home} – {v.away}")
    n=st.radio("Son maç sayısı",[5,10,15,20,30,50],index=1,horizontal=True)
    if v.league_id==12:
        import analysis11,duckdb
        with st.container(border=True):
            st.subheader('NBA · Maç öncesi arşiv')
            try:
                analysis11.render(v,n)
            except (duckdb.Error,OSError,KeyError,ValueError) as exc:
                st.warning('Yerel arşivde gerekli veri okunamadı. Arşivi güncelle ekranını kontrol et.')
                st.caption(str(exc)[:180])
        if not st.toggle('Oranlar, periyotlar ve API-Sports ayrıntılarını aç',value=True):return
    prev=studio.history(allg,v)
    st.caption("Aşağıdaki API-Sports sekmelerinde takım ve oyuncu geçmişi aynı ligin önceki günlerinden alınır. Eksikse üstteki Geçmiş sonuçları tamamla menüsünü aç.")
    stats,players,standing,odds,periods,trend=st.tabs(['Takımlar','Oyuncular','Puan durumu','Oran kıyası','Periyotlar','Oran değişimi'])
    if v.league_id==12 and st.checkbox('Bu eşleşmenin 2025–26 arşivini aç'):
        view(v)
    with players:studio.players(prev,v,n,key)
    with standing:studio.standings(prev,v,key)
    with trend:
        studio.moves(raw,v)
        with st.expander('Sonuçla eşleşen maç öncesi oranlar'):
            studio.results(allg[allg.league_id==v.league_id],raw)
    with odds:details(allg,raw,gid)
    with stats:studio.teams(prev,v,n)
    with periods:
        half=v.league_id==116 or all(v[k]==0 for k in ('hq1','hq3','aq1','aq3'))
        parts={'İlk yarı':'q2','İkinci yarı':'q4'} if half else {f'{i}. çeyrek':f'q{i}' for i in range(1,5)}
        parts['Uzatma']='ot'
        scores=pd.DataFrame({v.home:[v['h'+s] for s in parts.values()],v.away:[v['a'+s] for s in parts.values()]},index=parts.keys()).dropna(how='all')
        if scores.empty:st.caption('Bu maç için periyot skoru yok.')
        else:
            st.caption("GERÇEK KAYIT • API-Sports • maç durumu: "+str(v.status))
            st.dataframe(scores)
        if v.league_id==12:
            u12.quarter_panel(allg,v.home,v.away,v.tr,key="matchq12")
if __name__=='__main__':main()
