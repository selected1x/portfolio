import sqlite3, re, io, datetime, os
from pathlib import Path
from contextlib import contextmanager
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
ROOT=Path(__file__).resolve().parent
DB=ROOT/'arsiv.db'
@contextmanager
def connect(path=DB):
 c=sqlite3.connect(path,timeout=30);c.row_factory=sqlite3.Row
 try:
  with c: yield c
 finally:c.close()
def init():
 with connect() as c:
  c.execute('PRAGMA journal_mode=WAL')
  c.execute('CREATE TABLE IF NOT EXISTS final_meta(pid INTEGER PRIMARY KEY, revision INTEGER DEFAULT 0, updated TEXT, evidence TEXT, translation TEXT, exclusion TEXT)')
  c.execute('CREATE INDEX IF NOT EXISTS idx_origin_pid ON v3_origin(pid)')
def backup():
 folder=ROOT/'yedekler';folder.mkdir(exist_ok=True)
 dest=folder/('arsiv_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.db')
 with connect() as a, connect(dest) as b:a.backup(b)
 return dest
FIELDS=['yontem','orneklem','degisken','olcek','bulgu','notlar']
def save(pid,revision,decision,fields,evidence,translation,exclusion):
 with connect() as c:
  c.execute('BEGIN IMMEDIATE')
  old=c.execute('SELECT revision FROM final_meta WHERE pid=?',(pid,)).fetchone()
  if (old[0] if old else 0)!=revision:return False
  c.execute('INSERT OR REPLACE INTO v3_notes VALUES(?,?,?,?,?,?,?,?)',(pid,decision,*[fields[k] for k in FIELDS]))
  c.execute('INSERT OR REPLACE INTO final_meta VALUES(?,?,?,?,?,?)',(pid,revision+1,datetime.datetime.now().isoformat(timespec='seconds'),evidence,translation,exclusion))
 return True
PATTERNS={'Medya okuryazarlığı':r'media literacy|medya okuryazarl|digital literacy|dijital okuryazarl','Evlilik':r'marriage|marital|evlilik','Toplumsal cinsiyet':r'gender role|gender attitude|gender stereotyp|gender equality|toplumsal cinsiyet','Müdahale':r'intervention|pre.?test|post.?test|quasi.experimental|müdahale|ön test|son test','Ölçek':r'psychometric|scale validation|scale development|ölçek|geçerlik|güvenirlik','Genç örneklem':r'young adult|university student|college student|üniversite öğrenci|genç yetişkin|18\s*[–-]\s*24','Din ve feminizm':r'islamic feminis|muslim women|religiosity|islami feminiz|dindarlık|müslüman kadın','Sosyal medya':r'social media|sosyal medya|tiktok|instagram|manosphere|tradwife'}
def clues(text):
 sentences=re.split(r'(?<=[.!?])\s+|\n+',text or '')
 return {k:[s[:1000] for s in sentences if re.search(p,s,re.I)][:2] for k,p in PATTERNS.items() if re.search(p,text or '',re.I)}
def export(rows):
 w=Workbook();s=w.active;s.title='Kaynaklar';s.append(['Yazar(lar)','Yıl','Başlık','Yayın Türü','DOI/URL','Yöntem','Örneklem','Değişkenler','Ölçme Araçları','Ana Bulgu','Notlar'])
 for r in rows:s.append([r.get(k,'') for k in ['authors','year','title','publication_type','url',*FIELDS]])
 s.freeze_panes='D2';s.auto_filter.ref=s.dimensions
 for cell in s[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='24465B')
 for col,width in zip('ABCDEFGHIJK',[32,10,65,20,45,35,35,35,35,55,55]):s.column_dimensions[col].width=width
 for row in s.iter_rows(min_row=2):
  for cell in row:
   if cell.data_type=='f':cell.data_type='s'
   cell.alignment=Alignment(wrap_text=True,vertical='top')
 b=io.BytesIO();w.save(b);return b.getvalue()
