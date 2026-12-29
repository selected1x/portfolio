import streamlit as st
import pandas as pd
import plotly.graph_objects as go

CSS='''<style>
.block-container{max-width:1400px;padding-top:2.5rem}
[data-testid="stMetric"]{border:1px solid #80969855;border-radius:16px;padding:16px;border-top:3px solid #36b9a6}
.ml-hero{padding:24px;border:1px solid #36b9a655;border-radius:18px;background:linear-gradient(110deg,#36b9a61a,transparent);animation:ml-enter .45s ease-out}
.ml-hero h2{margin:0}.ml-hero p{margin:8px 0 0;opacity:.8}
@keyframes ml-enter{from{opacity:.3;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
@media(prefers-reduced-motion:reduce){.ml-hero{animation:none}}
</style>'''

def hero(title,subtitle):
    st.markdown(f'<div class="ml-hero"><h2>{title}</h2><p>{subtitle}</p></div>',unsafe_allow_html=True)

def academy():
    hero('MatchLab Akademi','Formülleri ezberleme. Değerleri değiştir, sonucu keşfet.')
    lesson=st.radio('Ders seç',['Şut verimliliği · TS%','Tempo ve rating','Oyuncu verimliliği · EFF'],horizontal=True)
    a,b=st.columns([1,1])
    with a:
        if lesson.startswith('Şut'):
            pts=st.slider('Sayı',0,60,28); fga=st.slider('Şut denemesi',1,40,19); fta=st.slider('Serbest atış denemesi',0,20,6)
            val=100*pts/(2*(fga+.44*fta)); unit='%'; name='TS'; limit=max(100,val*1.1)
            st.latex(r'TS\%=100\frac{PTS}{2(FGA+0.44FTA)}')
            st.caption('Bağımsız örnek girdiler; her kombinasyon gerçek bir maçta mümkün olmayabilir.')
            explanation='Aynı sayıyı daha az şut ve serbest atış denemesiyle üretmek TS değerini yükseltir.'
        elif lesson.startswith('Tempo'):
            pts=st.slider('Atılan sayı',50,180,112); opp=st.slider('Yenilen sayı',50,180,105); poss=st.slider('Tahmini hücum sayısı',60,140,100)
            val=100*pts/poss; unit=''; name='Hücum rating'; limit=max(180,val*1.1)
            st.metric('Savunma rating',f'{100*opp/poss:.1f}');st.metric('Net rating',f'{100*(pts-opp)/poss:+.1f}')
            explanation='Rating, takımları 100 hücum başına karşılaştırır. Hücum sayısı ile 48 dakikaya normalize edilen Pace aynı şey değildir.'
        else:
            pts=st.slider('Sayı',0,60,24); reb=st.slider('Ribaund',0,30,8); ast=st.slider('Asist',0,25,5); stocks=st.slider('Top çalma + blok',0,15,3); missed=st.slider('Kaçan şut + serbest atış',0,35,9); tov=st.slider('Top kaybı',0,15,3)
            val=pts+reb+ast+stocks-missed-tov;unit='';name='EFF';limit=max(60,val*1.1)
            explanation='EFF pozitif katkıları toplar, kaçan atışları ve top kayıplarını çıkarır. Savunmanın tamamını veya oyuncunun bağlamını ölçmez.'
    with b:
        fig=go.Figure(go.Indicator(mode='gauge+number',value=val,number={'suffix':unit,'valueformat':'.1f'},title={'text':name},gauge={'axis':{'range':[min(0,val),limit]},'bar':{'color':'#36b9a6'}}))
        fig.update_layout(height=280,margin=dict(l=30,r=30,t=45,b=20),paper_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig,use_container_width=True)
        st.info(explanation)
    st.caption('Eğitim simülasyonu · gerçek maç verisi değildir.')

def form_chart(names,games):
    fig=go.Figure()
    for name,f,color in zip(names,games,['#36b9a6','#e6a45c']):
        y=f.Fark.iloc[::-1].tolist();fig.add_scatter(x=list(range(1,len(y)+1)),y=y,name=name,mode='lines+markers',line=dict(color=color,width=3))
    fig.add_hline(y=0,line_dash='dot');fig.update_layout(height=340,hovermode='x unified',xaxis_title='Maç sırası · eskiden yeniye',yaxis_title='Sayı farkı',legend=dict(orientation='h'),margin=dict(l=10,r=10,t=30,b=10))
    st.plotly_chart(fig,use_container_width=True)
    st.caption('Sıfır üstü galibiyet, sıfır altı mağlubiyet. Her takımın kendi maç sırası gösterilir; tarihler aynı olmayabilir.')

# Additional visual layers; no external assets or network calls.
CSS += '''<style>
[data-testid="stSidebar"]{border-right:1px solid #36b9a633}
[data-testid="stSidebar"] [role="radiogroup"]{gap:.45rem}
[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px}
.stButton button{border-radius:10px;transition:transform .15s ease}
.stButton button:hover{transform:translateY(-2px)}
@media(prefers-reduced-motion:reduce){.stButton button{transition:none;transform:none!important}}
</style>'''

def match_overview(names,games):
    st.markdown('#### Form şeridi')
    for name,f in zip(names,games):
        st.write(name)
        marks=' '.join('🟢' if x>0 else '🔴' for x in f.Fark.iloc[::-1])
        st.write(marks)
    st.caption('Soldan sağa eski maçtan yeni maça. Yeşil galibiyet, kırmızı mağlubiyet.')
    form_chart(names,games)
    fig=go.Figure()
    for name,f,color in zip(names,games,['#36b9a6','#e6a45c']):
        fig.add_bar(name=name,x=['Attığı','Yediği'],y=[f.Attığı.mean(),f.Yediği.mean()],marker_color=color,text=[f'{f.Attığı.mean():.1f}',f'{f.Yediği.mean():.1f}'],textposition='auto')
    fig.update_layout(barmode='group',height=300,yaxis_title='Sayı / maç',legend=dict(orientation='h'),margin=dict(t=15,b=15))
    st.plotly_chart(fig,use_container_width=True)
    with st.expander('Bu grafikleri nasıl okumalıyım?'):
        st.write('Sayı farkı hücum ve savunmanın birlikte sonucudur. Atılan sayı tek başına hücum verimliliği değildir; tempo da önemlidir. Rating için Takımlar bölümüne geç.')
    rows=[]
    for name,f in zip(names,games):
        rows.append({'Takım':name,'Maç':len(f),'Galibiyet %':100*(f.Fark>0).mean(),'Fark':f.Fark.mean(),'Fark sapması':f.Fark.std()})
    st.dataframe(pd.DataFrame(rows).round(2),hide_index=True,use_container_width=True)
    st.caption('Sapma, maçlar arasındaki değişkenliği gösterir; tek başına gelecekteki performansı ölçmez.')
    out=pd.concat([f.assign(Takım=name) for name,f in zip(names,games)])
    st.download_button('Karşılaştırma verisini indir',out.to_csv(index=False).encode('utf-8-sig'),'matchlab_karsilastirma.csv')

_basic_academy=academy
def academy():
    mode=st.radio('Öğrenme alanı',['İnteraktif hesaplayıcılar','Şut laboratuvarı','Kendini test et','Terimler sözlüğü'],horizontal=True)
    if mode=='İnteraktif hesaplayıcılar':_basic_academy();return
    hero('MatchLab Akademi','Kavramları keşfet ve kendi sonuçlarını üret.')
    if mode=='Şut laboratuvarı':
        c,d=st.columns(2)
        with c:
            a=st.slider('İki sayılık deneme',0,30,12);b=st.slider('İki sayılık isabet',0,a,min(a,6)) if a else 0
            x=st.slider('Üç sayılık deneme',0,25,8);y=st.slider('Üç sayılık isabet',0,x,min(x,3)) if x else 0
            f=st.slider('Serbest atış denemesi',0,20,5);g=st.slider('Serbest atış isabeti',0,f,min(f,4)) if f else 0
        with d:
            pts=2*b+3*y+g;den=2*(a+x+.44*f)
            st.metric('Toplam sayı',pts);st.metric('TS%',f'{100*pts/den:.1f}%' if den else '—');st.metric('eFG%',f'{100*(b+1.5*y)/(a+x):.1f}%' if a+x else '—')
            fig=go.Figure(go.Bar(x=['2 sayı','3 sayı','Serbest'],y=[2*b,3*y,g],marker_color=['#36b9a6','#e6a45c','#7998dc']));fig.update_layout(height=250,yaxis_title='Üretilen sayı');st.plotly_chart(fig,use_container_width=True)
        st.caption('Simülasyon: isabetler deneme sayısını aşamaz. Gerçek maç verisi değildir.')
    elif mode=='Kendini test et':
        qs=[('Aynı sayı daha az şutla üretilirse TS% genellikle ne olur?',['Artar','Azalır','Değişmez'],0,'Daha az denemeyle aynı sayı, daha yüksek verimlilik.'),('Savunma ratingi neyi ölçer?',['Maç başına ribaund','100 hücum başına yenilen sayı','Şut yüzdesi'],1,'Düşük savunma ratingi daha az sayı yenildiğini gösterir.'),('Net rating nasıl hesaplanır?',['Hücum + savunma','Tempo × sayı','Hücum rating − savunma rating'],2,'İki rating arasındaki farktır.')]
        with st.form('quiz11'):
            answers=[st.radio(q,opts,index=None,key=f'quiz{i}') for i,(q,opts,_,_) in enumerate(qs)];done=st.form_submit_button('Sonuçları gör')
        if done:
            st.metric('Doğru cevap',f'{sum(ans==opts[idx] for ans,(_,opts,idx,_) in zip(answers,qs))}/{len(qs)}')
            for ans,(q,opts,idx,why) in zip(answers,qs):st.write(('✓ ' if ans==opts[idx] else '• ')+why)
    else:
        terms={'TS%':'İki, üç sayı ve serbest atışları birlikte değerlendiren skor verimliliği.','eFG%':'Üç sayılık isabetlere ek ağırlık veren saha içi şut yüzdesi.','Pace':'48 dakikaya normalize edilmiş hücum temposu.','ORtg':'100 hücum başına atılan sayı.','DRtg':'100 hücum başına yenilen sayı.','Net Rating':'ORtg eksi DRtg.','EFF':'Temel olumlu istatistiklerden kaçan atış ve top kayıplarını çıkaran ölçü.','Backtest':'Bir yöntemin yalnızca geçmişte bilinebilecek verilerle sınanması.'}
        q=st.text_input('Terim ara').casefold()
        for term,desc in terms.items():
            if q in (term+' '+desc).casefold():
                with st.expander(term,expanded=True):st.write(desc)
