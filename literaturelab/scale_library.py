import re, io
from urllib.parse import quote_plus
import pandas as pd
import streamlit as st
from core import connect
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
TOPICS={
'Dijital medya':r'media literacy|digital literacy|medya okuryazarl|dijital okuryazarl|algorithmic awareness|algorithmic media|algoritmik|social media competence|sosyal medya yeter',
'Evlilik':r'marital attitude|marriage attitude|attitudes? toward marriage|evlilik|marital expectation',
'Toplumsal cinsiyet':r'gender role|gender attitude|gender equality|sexism|cinsiyet rol|cinsiyetçilik|cinsiyet eşit',
'Manosfer ve erkeklik':r'manosphere|manosfer|masculinity|male role norms|male dominance|misogyn|erkeklik|kadın düşman|red pill|incel',
'Tradwife ve kadın rolleri':r'tradwife|traditional gender|traditional women|benevolent sexism|internalized misogyny|geleneksel kadın|korumacı cinsiyet|içselleştirilmiş kadın',
'Din ve feminizm':r'islamic feminis|muslim feminis|muslim women|religiosity|religious attitude|feminist identity|dindarl|din[iî] tutum|müslüman kadın|islami feminiz'}
PSY=r'psychometric|validity|reliability|validation|scale development|factor analysis|cronbach|geçerlik|geçerlilik|güvenirlik|güvenilirlik|ölçek gelişt|ölçek uyarl|faktör analiz'
SCALE=r'\bscale\b|questionnaire|inventory|instrument|ölçe[kğ]|anket|envanter'
TR=r'turkish adaptation|turkish version|turkish form|türkçe uyarl|türkçe form|türkçeye uyarl|turkish validation'
SEEDS=[('Yeni Medya Okuryazarlığı Ölçeği','Dijital medya','Koc Barut new media literacy scale'),('Dijital Okuryazarlık Ölçeği','Dijital medya','Hamutoğlu dijital okuryazarlık ölçeği'),('Algoritmik Medya İçerik Farkındalık Ölçeği','Dijital medya','Ak Kamalı Arslantaş algoritmik medya içerik farkındalık'),('Sosyal Medya Yeterlik Ölçeği','Dijital medya','Tuğtekin social media competence scale'),('Evlilik Tutumu Ölçeği','Evlilik','Öz Soysal Uz Baş Aysan evlilik tutumu'),('İnönü Evlilik Tutum Ölçeği','Evlilik','İnönü evlilik tutum ölçeği'),('Toplumsal Cinsiyet Rolleri Tutum Ölçeği','Toplumsal cinsiyet','Zeyneloğlu Terzioğlu toplumsal cinsiyet rolleri tutum'),('Çelişik Duygulu Cinsiyetçilik Ölçeği','Toplumsal cinsiyet','Sakallı Uğurlu çelişik duygulu cinsiyetçilik'),('Geleneksel Erkeklik İdeolojisi Ölçeği','Manosfer ve erkeklik','Türkoğlu Sakallı geleneksel erkeklik ideolojisi'),('Kadın Düşmanlığı Ölçeği','Manosfer ve erkeklik','Baydar Kılıç Serpen Günay hostility toward women'),('İçselleştirilmiş Kadın Düşmanlığı Ölçeği','Tradwife ve kadın rolleri','içselleştirilmiş kadın düşmanlığı ölçeği Türkçe'),('Bireysel ve Toplumsal Hayatta Dindarlık Ölçeği','Din ve feminizm','Karabağ bireysel toplumsal hayatta dindarlık'),('Ok-Dinî Tutum Ölçeği','Din ve feminizm','Üzeyir Ok dini tutum ölçeği')]
def candidates(df):
 t=(df.title.fillna('')+' '+df.abstract.fillna('')).astype(str)
 p=t.str.contains(PSY,case=False,regex=True);s=t.str.contains(SCALE,case=False,regex=True)
 matches=pd.DataFrame({k:t.str.contains(v,case=False,regex=True) for k,v in TOPICS.items()})
 out=df.loc[p&s&matches.any(axis=1)].copy();out['konular']=matches.loc[out.index].apply(lambda r:', '.join(r.index[r]),axis=1);out['turkce_ipucu']=t.loc[out.index].str.contains(TR,case=False,regex=True);out['oncelik']=out.turkce_ipucu.astype(int)*3+out.title.str.contains(PSY,case=False,regex=True).astype(int)*2
 return out.sort_values(['oncelik','year'],ascending=False)
def init_scales():
 with connect() as c:c.execute('CREATE TABLE IF NOT EXISTS scale_notes(pid INTEGER PRIMARY KEY, durum TEXT, tur TEXT, ad TEXT, yapi TEXT, madde TEXT, altboyut TEXT, orneklem TEXT, guvenirlik TEXT, gecerlik TEXT, mudahale TEXT, izin TEXT, kanit TEXT, notlar TEXT, revision INTEGER NOT NULL DEFAULT 1)')
FIELDS=['durum','tur','ad','yapi','madde','altboyut','orneklem','guvenirlik','gecerlik','mudahale','izin','kanit','notlar']
LABELS=['Durum','Çalışma türü','Ölçek adı','Ölçülen yapı','Madde sayısı','Alt boyutlar','Örneklem ve yaş','Güvenirlik','Geçerlik','Ön test / son test kanıtı','Kullanım izni','Kaynak / sayfa kanıtı','Notlar']
def save_scale(pid,values,rev):
 with connect() as c:
  c.execute('BEGIN IMMEDIATE');old=c.execute('SELECT revision FROM scale_notes WHERE pid=?',(pid,)).fetchone()
  if (old[0] if old else 0)!=rev:return False
  c.execute('INSERT OR REPLACE INTO scale_notes(pid,'+','.join(FIELDS)+',revision) VALUES('+','.join('?' for _ in range(len(FIELDS)+2))+')',(pid,*values,rev+1));return True
def excel(rows):
 w=Workbook();s=w.active;s.title='Ölçekler';s.append(['Yayın başlığı','Yazarlar','Yıl','DOI','URL',*LABELS])
 for r in rows:s.append([r.get(k,'') for k in ['title','authors','year','doi','url',*FIELDS]])
 for cell in s[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='24465B')
 for row in s.iter_rows(min_row=2):
  for cell in row:
   if cell.data_type=='f':cell.data_type='s'
   cell.alignment=Alignment(wrap_text=True,vertical='top')
 for col in s.columns:s.column_dimensions[col[0].column_letter].width=32
 s.freeze_panes='C2';s.auto_filter.ref=s.dimensions;b=io.BytesIO();w.save(b);return b.getvalue()
def render(df):
 init_scales();st.subheader('Ölçek Kütüphanesi');st.info('Otomatik adaylar doğrulanmış ölçek değildir. Türkçe uyarlama, yaş ve psikometrik özellikleri kaynak metinden kontrol et.')
 tab,seed,selected=st.tabs(['Arşivde ölçek ara','Önerilen ölçek isimleri','Kaydedilenler ve Excel'])
 with connect() as c:notes=pd.read_sql_query('SELECT * FROM scale_notes',c).fillna('')
 with tab:
  out=candidates(df);st.metric('Arşivde psikometri ve konu eşleşmesi',len(out));topic=st.selectbox('Konu',['Tümü',*TOPICS]);q=st.text_input('Ölçek, başlık veya özet ara');tr=st.checkbox('Sadece Türkçe uyarlama ifadesi bulunanlar');
  if topic!='Tümü':out=out[out.konular.str.contains(topic,regex=False)]
  if q:out=out[(out.title+' '+out.abstract+' '+out.authors).str.contains(q,case=False,regex=False)]
  if tr:out=out[out.turkce_ipucu]
  st.caption(f'{len(out)} aday yayın')
  if not out.empty:
   ids=out.id.tolist();labels=dict(zip(out.id,out.title));pid=int(st.selectbox('İncelenecek yayın',ids,format_func=lambda x:labels[x]));r=out[out.id==pid].iloc[0];st.write(r.authors,r.year);st.caption(r.konular);st.write(r.abstract or 'Özet yok.')
   for label,url in [('Yayın',r.url),('PDF',r.pdf_url),('Google Scholar','https://scholar.google.com/scholar?q='+quote_plus(r.title)),('Alternatif PDF','https://www.google.com/search?q='+quote_plus(r.title+' filetype:pdf'))]:
    if str(url).startswith(('http://','https://')):st.link_button(label,url)
   old=notes[notes.pid==pid];v=old.iloc[0].to_dict() if not old.empty else {};rev=int(v.get('revision',0))
   with st.form(f'scale_{pid}_{rev}'):
    opts=['İncelenmeli','Aday olarak seçildi','Kaynakla doğrulandı','Uygun değil'];types=['Belirsiz','Türkçe uyarlama','Özgün geliştirme','Diğer psikometrik çalışma'];vals=[st.selectbox('Durum',opts,index=opts.index(v.get('durum')) if v.get('durum') in opts else 0),st.selectbox('Çalışma türü',types,index=types.index(v.get('tur')) if v.get('tur') in types else 0)]
    vals.extend(st.text_area(label,value=str(v.get(k,''))) for k,label in zip(FIELDS[2:],LABELS[2:]))
    if st.form_submit_button('Ölçek notunu kaydet'):
     if vals[0]=='Kaynakla doğrulandı' and not vals[-2].strip():st.error('Doğrulama için kaynak / sayfa kanıtı gir.')
     elif save_scale(pid,vals,rev):st.rerun()
     else:st.error('Başka oturumda değişti; sayfayı yenile.')
 with seed:
  st.caption('Önceki konuşmada önerilen isimler; bibliyografik ve psikometrik doğrulama bekliyor.')
  for name,topic,query in SEEDS:
   with st.expander(name):
    st.caption(topic);st.link_button('Google Scholar', 'https://scholar.google.com/scholar?q='+quote_plus(query));st.link_button('Türkçe kaynak ara','https://www.google.com/search?q='+quote_plus(query+' geçerlik güvenirlik'))
 with selected:
  merged=notes.merge(df[['id','title','authors','year','doi','url']],left_on='pid',right_on='id',how='left').fillna('');st.dataframe(merged[['title','durum','tur','ad']],hide_index=True);st.download_button('Ölçek Excel dosyasını indir',excel(merged.to_dict('records')),'Olcek_Kutuphanesi.xlsx')
