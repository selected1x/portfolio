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
