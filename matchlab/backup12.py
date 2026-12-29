from pathlib import Path
from datetime import datetime
import shutil,sqlite3
root=Path(__file__).resolve().parent
out=root/'backups'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');out.mkdir(parents=True)
for p in root.iterdir():
    if p.suffix in ('.sqlite','.db'):
        with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(out/p.name) as dst:src.backup(dst)
    elif p.suffix in ('.duckdb','.json'):
        if p.with_name(p.name+'.wal').exists():raise SystemExit('DuckDB WAL mevcut; uygulamayi kapatip tekrar deneyin.')
        shutil.copy2(p,out/p.name)
print(out)
