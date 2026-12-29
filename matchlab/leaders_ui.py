import streamlit as st
import pandas as pd
import leaders
import living_ui as living
import connected as cn

@st.cache_data(max_entries=12)
def teams_cached(stamp,n):return leaders.team_table(living.data(stamp),n)

def showcase(d):
    st.subheader('Lig vitrini · Arşiv liderleri')
    if d.empty:st.info('Oyuncu arşivi boş.');return
    n=st.radio('Performans penceresi',[5,10,15,20,50],horizontal=True,key='leaders_n')
    cut=d.date.max();stamp=(living.ROOT/'box_scores.csv').stat().st_mtime_ns
    st.caption(f'Tarihsel veri · {cut:%d.%m.%Y} kesimi · canlı form değildir. Takımların ve oyuncuların son maç tarihleri farklı olabilir.')
    r=living.results(stamp,cut.date(),n,20,15)
    r=[x for x in r if (cut-x['date']).days<=30 and x['ref_n']>=10]
    t=teams_cached(stamp,n)
    if not t.empty:t=t[(cut-t['last']).dt.days<=30]
    cards=[]
    hot=[x for x in r if x['state']=='ON FIRE']
    if hot:
        x=max(hot,key=lambda x:x['score']);cards.append(('🔥 En formda oyuncu',x['player'],f"{x['score']:+.1f} momentum",'player',x['player_id'],f"{n} maç / {x['ref_n']} referans · {x['date']:%d.%m.%Y}"))
    else:st.caption('ON FIRE eşiğini karşılayan uygun oyuncu yok.')
    if r:
        x=max(r,key=lambda x:x['recent']['gs36']);cards.append(('⚡ Üretim lideri',x['player'],f"{x['recent']['gs36']:.1f} GS/36",'player',x['player_id'],f'{n} maç · dakika başına üretim'))
    specs=[('🏆 En formda takım','win','%',False,'Galibiyet yüzdesi; eşitlikte sayı farkı'),('🎯 Şut verimliliği','ts','%',False,'Toplam TS%'),('🛡️ En az sayı yiyen','allowed',' sayı',True,'Maç başına rakip sayısı; tempo düzeltmesi yok'),('⚡ Hücum üretimi','pts',' sayı',False,'Maç başına sayı'),('🏹 Üçlük isabeti','three','%',False,'Toplam 3PM / 3PA'),('🧲 Hücum ribaundu','orb','',False,'Maç başına hücum ribaundu'),('🤝 Pas ekonomisi','ratio','',False,'Toplam asist / top kaybı'),('🔒 Top güvenliği','tov','',True,'Maç başına top kaybı'),('🎯 Serbest atış','ft','%',False,'Toplam FTM / FTA'),('📈 En çok gelişen takım','improve',' sayı',False,'Önceki eşit pencereye göre sayı farkı değişimi'),('🧭 En istikrarlı fark','consistency','',True,'Sayı farkının örneklem standart sapması')]
    if not t.empty:
        for title,col,unit,asc,desc in specs:
            a=t.dropna(subset=[col]).sort_values([col,'margin','team'],ascending=[asc,False,True]);
            if a.empty:continue
            x=a.iloc[0];cards.append((title,x["team"],f'{x[col]:.1f}{unit}','team',x["team"],f'{desc} · {n} maç · {x["last"]:%d.%m.%Y}'))
    else:st.info('Bu pencere için yeterli, eşleşmiş takım box-score kaydı yok.')
    for i,(title,name,val,kind,ident,desc) in enumerate(cards):
        if i%3==0:columns=st.columns(3)
        with columns[i%3]:
            with st.container(border=True):
                st.caption(title);st.metric(str(name),val);st.caption(desc);cn.link(kind,ident,'Profili aç',f'leader_{i}')
    with st.expander('Takım liderlik tablosu ve metodoloji'):
        st.caption('Kaynak: yerel ESPN/hoopR oyuncu box-score arşivi. İki takımın dakika toplamı tam görünen maçlar kullanılır; bu kontrol veri doğruluğunu garanti etmez. Son N geçerli maç; rakip/tempo düzeltmesi yok. İstatistik liderliği genel takım gücü değildir.')
        if not t.empty:st.dataframe(t.round(2),hide_index=True);st.download_button('Liderlik tablosunu indir',t.to_csv(index=False).encode('utf-8-sig'),'liderler.csv')
