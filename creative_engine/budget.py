"""Persistent local daily request budget; SQLite transactions prevent races."""
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
from contextlib import contextmanager

class DailyLimit(RuntimeError): pass
class DailyBudget:
    def __init__(self,path,limit,scope="creative-engine"):
        if type(limit) is not int or not 1<=limit<=10000: raise ValueError("Invalid daily limit")
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.limit=limit; self.scope=scope
        with sqlite3.connect(self.path,timeout=20) as db:
            db.execute("CREATE TABLE IF NOT EXISTS usage (scope TEXT, day TEXT, requests INTEGER NOT NULL, PRIMARY KEY(scope, day))")
    def reserve(self):
        day=datetime.now(timezone.utc).date().isoformat()
        with sqlite3.connect(self.path,timeout=20,isolation_level=None) as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT requests FROM usage WHERE scope=? AND day=?",(self.scope,day)).fetchone()
            count=row[0] if row else 0
            if count>=self.limit:
                db.execute("ROLLBACK"); raise DailyLimit("Persistent daily request limit reached")
            db.execute("INSERT INTO usage(scope,day,requests) VALUES(?,?,1) ON CONFLICT(scope,day) DO UPDATE SET requests=requests+1",(self.scope,day))
            db.execute("COMMIT")
        return count+1

@contextmanager
def output_lock(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    lock=folder/".production-lock"
    try: lock.mkdir()
    except FileExistsError: raise RuntimeError("Output directory already locked; verify no producer is running before manual removal") from None
    try: yield
    finally: lock.rmdir()
