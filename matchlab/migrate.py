from pathlib import Path
import sqlite3,os,tempfile
def migrate(src,dst):
    src=Path(src).resolve()
    if not src.is_file() or dst.exists():raise ValueError("Kaynak bulunamadı veya V7 arşivi zaten var. Üzerine yazılmadı.")
    with tempfile.TemporaryDirectory(dir=dst.parent) as td:
        temp=Path(td)/'copy.sqlite'
        with sqlite3.connect(src.as_uri()+'?mode=ro',uri=True) as a,sqlite3.connect(temp) as b:
            if not a.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='basketball_api_games'").fetchone():raise ValueError("V6 basketbol tablosu bulunamadı.")
            a.backup(b)
            if b.execute("pragma quick_check").fetchone()[0]!='ok':raise ValueError('Arşiv kontrolü başarısız.')
        a.close();b.close()
        with dst.open('xb') as out,temp.open('rb') as inp:
            import shutil
            shutil.copyfileobj(inp,out)
if __name__=='__main__':
    from tkinter.filedialog import askopenfilename
    path=askopenfilename(title="V6 klasöründeki multisport.sqlite dosyasını seç",filetypes=[('SQLite','*.sqlite')])
    if path:
        migrate(path,Path(__file__).with_name('multisport.sqlite'))
        print("Arşiv kopyalandı. MatchLab açılıyor.")
