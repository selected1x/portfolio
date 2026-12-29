import streamlit as st, pandas as pd, os,hmac
from core import *
from scale_library import render as render_scales
from urllib.parse import quote_plus
st.set_page_config(page_title='LiteratureLab | Araştırma masası',page_icon='📚',layout='wide')
pw=os.getenv('LITERATURELAB_PASSWORD','')
if not pw:st.error('Başlatıcı ile açın.');st.stop()
if not st.session_state.get('auth'):
 st.title('LiteratureLab');st.caption('Araştırma çalışma alanı')
 with st.form('login'):
  entered=st.text_input('Erişim parolası',type='password');go=st.form_submit_button('Giriş yap',type='primary')
 if go:
  if hmac.compare_digest(entered.encode(),pw.encode()):st.session_state.auth=True;st.rerun()
  else:st.error('Parola yanlış.')
 st.stop()
init()
@st.cache_data(ttl=300)
def archive():
 with connect() as c:return pd.read_sql_query('SELECT p.*,r.kategori,r.gerekce,r.puan,r.yas,r.kanit FROM publications p JOIN v3_review r ON p.id=r.pid',c).fillna('')
with connect() as c:
 notes=pd.read_sql_query('SELECT * FROM v3_notes',c);meta=pd.read_sql_query('SELECT * FROM final_meta',c)
df=archive().merge(notes,left_on='id',right_on='pid',how='left').drop(columns='pid').merge(meta,left_on='id',right_on='pid',how='left').drop(columns='pid');df['karar']=df.karar.fillna('İncelenmedi');df['revision']=df.revision.fillna(0).astype(int);df=df.fillna('')
if 'page' not in st.session_state:st.session_state.page='Başlangıç'
page=st.sidebar.radio('Çalışma alanı',['Başlangıç','Makale incele','Ölçek ve müdahale','Ölçek Kütüphanesi','Seçtiklerim ve Excel','Tüm arşiv','Yardım ve yedek'],key='page')
st.sidebar.caption('Öneriler ön elemedir; doğrulanmış akademik sonuç değildir.')
if st.sidebar.button('Çıkış'):st.session_state.clear();st.rerun()
st.title('LiteratureLab');st.caption('Dijital medya okuryazarlığı · Evlilik tutumları · Toplumsal cinsiyet rolleri')
if st.session_state.pop('saved',False):st.success('Karar ve notlar kaydedildi.')
if page=='Başlangıç':
 with st.expander('Merhaba, hoş geldin! · Kullanım rehberi', expanded=True):
  st.markdown('Yayınları inceleyin, kararları kaydedin ve seçilen kayıtları Excel dosyasına aktarın.')
 a,b,d=st.columns(3);a.metric('Arşiv',len(df));b.metric('İncelenen',sum(df.karar!='İncelenmedi'));d.metric('Seçilen',sum(df.karar=='Dahil et'))
 st.subheader('Bugün nereden başlayalım?');st.write('Önce temel değişken adaylarını incele. Özeti oku, kararını kaydet ve sıradaki yayına geç. Ayrıntılı alanları daha sonra doldurabilirsin.')
 def nav(p):st.session_state.page=p
 st.button('Makale incelemeye başla',type='primary',on_click=nav,args=('Makale incele',));st.button('Ölçek ve müdahale adayları',on_click=nav,args=('Ölçek ve müdahale',));st.button('Seçtiklerimi aç',on_click=nav,args=('Seçtiklerim ve Excel',))
 st.subheader('Okuma grupları');st.dataframe(df.groupby(['kategori','karar']).size().unstack(fill_value=0).sort_index(),use_container_width=True)
 st.info('Öncelik sırası otomatik kavram eşleşmelerinden gelir. Yaş, yöntem, bulgu ve uygunluk ayrıca doğrulanmalıdır.')
 st.stop()
if page=='Ölçek Kütüphanesi':
 render_scales(df);st.stop()
if page=='Yardım ve yedek':
 st.subheader('Çalışma rehberi');st.write('Dahil et: araştırmanda kullanmayı düşündüğün yayın. Sonra incele: tam metin veya ek bilgi gerekli. Dışla: kapsam dışı. Bilinmeyen alanları boş bırak. Kanıt alanına sayfa numarası veya özgün alıntı yaz.')
 st.write('Yedek tüm arşivi ve ortak araştırma notlarını içerir. Yalnızca yetkili kişilerle paylaş.')
 if st.button('Güvenli yedek oluştur'):st.session_state.backup_path=str(backup())
 if st.session_state.get('backup_path'):
  p=Path(st.session_state.backup_path);st.download_button('Yedeği indir',p.read_bytes(),p.name)
 st.stop()
if page=='Seçtiklerim ve Excel':
 st.subheader('Seçtiklerim');chosen=df[df.karar=='Dahil et'];st.dataframe(chosen[['title','year','authors','yontem','olcek']].rename(columns={'title':'Başlık','year':'Yıl','authors':'Yazarlar','yontem':'Yöntem','olcek':'Ölçek'}),hide_index=True,use_container_width=True)
 st.download_button('Excel matrisini indir',export(chosen.to_dict('records')),'Literatur_Matrisi.xlsx',type='primary');st.caption('Yalnızca dahil edilen yayınlar; akademik alanlar kaydedilen notlardan gelir.');st.stop()
st.subheader(page)
cats=sorted(df.kategori.unique());default=cats if page=='Tüm arşiv' else [x for x in cats if x.startswith('B' if page=='Ölçek ve müdahale' else 'A')]
with st.expander('Arama ve filtreler',expanded=True):
 q=st.text_input('Başlık, yazar veya özette ara');groups=st.multiselect('Okuma grubu',cats,default=default,key='groups_'+page);status=st.selectbox('Karar',['İncelenmedi','Sonra incele','Dahil et','Dışla','Tümü'],index=4 if page=='Tüm arşiv' else 0,key='status_'+page);topic=st.selectbox('Konu',['Tümü',*PATTERNS]);youth=st.checkbox('Genç örneklem ifadesi');hasabs=st.checkbox('Sadece özeti olanlar')
sub=df[df.kategori.isin(groups)]
if status!='Tümü':sub=sub[sub.karar==status]
text=sub.title+' '+sub.abstract
if topic!='Tümü':sub=sub[text.str.contains(PATTERNS[topic],case=False,regex=True)]
if q:sub=sub[(sub.title+' '+sub.authors+' '+sub.abstract).str.contains(q,case=False,regex=False)]
if youth:sub=sub[(sub.title+' '+sub.abstract).str.contains(PATTERNS['Genç örneklem'],case=False,regex=True)]
if hasabs:sub=sub[sub.abstract!='']
sub=sub.sort_values(['puan','year'],ascending=False);st.caption(f'{len(sub)} yayın eşleşti')
if sub.empty:st.info('Sonuç yok. Filtreleri genişlet.');st.stop()
ids=sub.id.tolist();labels=dict(zip(sub.id,sub.title));key='pick_'+page
if st.session_state.get(key) not in ids:st.session_state[key]=ids[0]
def move(delta):
 i=ids.index(st.session_state[key]);st.session_state[key]=ids[max(0,min(len(ids)-1,i+delta))]
a,b=st.columns(2);a.button('← Önceki',on_click=move,args=(-1,));b.button('Sonraki →',on_click=move,args=(1,));pid=int(st.selectbox('Makale',ids,format_func=lambda x:labels[x],key=key));r=sub[sub.id==pid].iloc[0];st.progress((ids.index(pid)+1)/len(ids),text=f'{ids.index(pid)+1} / {len(ids)}')
st.markdown('### '+r.title);st.write(r.authors);st.caption(f'{r.year} · {r.source} · {r.karar}');st.info('Öneri nedeni: '+r.gerekce+' | '+r.yas)
for label,url in [('Yayın sayfası',r.url),('PDF bağlantısı',r.pdf_url)]:
 if str(url).startswith(('https://','http://')):st.link_button(label,url)
st.link_button('Google Scholar’da ara','https://scholar.google.com/scholar?q='+quote_plus(r.title))
st.link_button('Alternatif PDF ara','https://www.google.com/search?q='+quote_plus(r.title+' filetype:pdf'))
st.markdown('**Orijinal özet**');st.write(r.abstract or 'Özet bulunamadı.')
with connect() as c:tr=c.execute('SELECT abstract_tr FROM trdizin_metadata WHERE publication_id=? AND length(abstract_tr)>0 LIMIT 1',(pid,)).fetchone()
if tr and tr[0]!=r.abstract:
 with st.expander('Kaynakta bulunan Türkçe özet',expanded=True):st.write(tr[0])
with st.expander('Özetten otomatik bulunan ipuçları',expanded=True):
 st.caption('Aşağıdakiler özgün metinden alınan cümlelerdir; yöntem veya bulgu doğrulaması değildir.')
 for k,v in clues(r.abstract).items():
  st.markdown('**'+k+'**');st.write('\n\n'.join(v))
with st.expander('Arama geçmişi'):
 with connect() as c:st.dataframe(pd.read_sql_query('SELECT source,theme,query FROM v3_origin WHERE pid=?',c,params=(pid,)),hide_index=True)
with st.form(f'review_{pid}_{r.revision}'):
 choices=['İncelenmedi','Dahil et','Sonra incele','Dışla'];decision=st.radio('Kararın',choices,index=choices.index(r.karar) if r.karar in choices else 0,horizontal=True)
 exclusion=st.selectbox('Dışlama nedeni (varsa)',['','Konu dışı','Yanlış örneklem','Yanlış değişken','Yayın türü','Yetersiz bilgi','Diğer'],index=['','Konu dışı','Yanlış örneklem','Yanlış değişken','Yayın türü','Yetersiz bilgi','Diğer'].index(r.exclusion) if r.exclusion in ['','Konu dışı','Yanlış örneklem','Yanlış değişken','Yayın türü','Yetersiz bilgi','Diğer'] else 0)
 with st.expander('Akademik matrisi doldur (isteğe bağlı)'):
  fields={k:st.text_area(label,value=str(r[k])) for k,label in zip(FIELDS,['Yöntem','Örneklem ve yaş','Değişkenler','Ölçme araçları','Ana bulgu','Araştırmama katkısı / notlar'])};evidence=st.text_area('Kanıt / sayfa numarası',value=r.evidence);translation=st.text_area('Türkçe özet notum',value=r.translation)
 submitted=st.form_submit_button('Kaydet ve devam et',type='primary')
 if submitted:
  if save(pid,int(r.revision),decision,fields,evidence,translation,exclusion):st.session_state.saved=True;st.rerun()
  else:st.error('Bu kayıt başka bir oturumda değişti. Sayfayı yenileyip tekrar kontrol et.')
