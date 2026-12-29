"""Create a local archive containing two fictional records, only on first run."""
import sqlite3
from core import DB, init

SCHEMA = """
CREATE TABLE publications(
    id INTEGER PRIMARY KEY, doi TEXT, title TEXT, title_key TEXT UNIQUE,
    authors TEXT, year INTEGER, publication_type TEXT, abstract TEXT,
    url TEXT, pdf_url TEXT, citations INTEGER, source TEXT, theme TEXT,
    query TEXT, status TEXT DEFAULT 'pending');
CREATE TABLE v3_origin(pid INTEGER,source TEXT,theme TEXT,query TEXT);
CREATE TABLE v3_review(pid INTEGER PRIMARY KEY,kategori TEXT,gerekce TEXT,puan INTEGER,yas TEXT,kanit TEXT);
CREATE TABLE v3_notes(pid INTEGER PRIMARY KEY,karar TEXT,yontem TEXT,orneklem TEXT,degisken TEXT,olcek TEXT,bulgu TEXT,notlar TEXT);
CREATE TABLE trdizin_metadata(publication_id INTEGER,abstract_tr TEXT);
"""

def seed():
    if DB.exists():
        raise FileExistsError("Existing archive left intact")
    DB.touch(exist_ok=False)
    db = sqlite3.connect(DB)
    try:
        db.executescript(SCHEMA)
        for pid, topic, group in [(1, "Digital literacy", "A"), (2, "Scale validation", "B")]:
            db.execute("""INSERT INTO publications
                (id, title, authors, year, abstract, source, citations, theme)
                VALUES (?, ?, 'Demo', 2025, ?, 'Demo', 0, ?)""",
                (pid, "Demo — " + topic, topic + " in a fictional sample of university students.", topic))
            db.execute("INSERT INTO v3_origin VALUES(?, 'Demo', ?, ?)", (pid, topic, topic))
            db.execute("INSERT INTO v3_review VALUES(?, ?, 'Demo', 1, '18–24', 'Demo')", (pid, group))
        db.commit()
    finally:
        db.close()
    init()

if __name__ == "__main__":
    seed()
