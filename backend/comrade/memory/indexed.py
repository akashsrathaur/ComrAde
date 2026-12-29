"""Local facts with transactional import and ephemeral full-text indexes."""
from contextlib import contextmanager, closing
import json
from pathlib import Path
import re
import sqlite3
import time

from .store import Fact, FactStore, _default_fact_path, _cross_process_lock, TRUST_TRUSTED

STOP = set("a an the how what which my me do you we i is are can to please for on of it that in about remember prefer use".split())


def ranked(facts, query, limit):
    trusted = [f for f in facts if f.trusted_for_recall]
    terms = list(dict.fromkeys(t for t in re.findall(r"\w+", query.casefold()) if t not in STOP))[:24]
    if not trusted or limit <= 0:
        return []
    if not terms:
        return trusted[-limit:][::-1]
    # No persistent FTS shadow tables containing deleted preferences.
    with closing(sqlite3.connect(":memory:")) as index:
        index.execute("CREATE VIRTUAL TABLE search USING fts5(text, tokenize='porter unicode61')")
        index.executemany("INSERT INTO search(text) VALUES(?)", ((f.text,) for f in trusted))
        ids = index.execute("SELECT rowid FROM search WHERE search MATCH ? ORDER BY rank,rowid DESC LIMIT ?",
                            (" OR ".join('"'+term+'"' for term in terms), limit))
        return [trusted[i-1] for (i,) in ids]


class IndexedStore(FactStore):
    def __init__(self, path=None, max_facts=1000):
        self.legacy = Path(path or _default_fact_path()).expanduser()
        self.path = Path(str(self.legacy)+".sqlite3")
        self.limit = int(max_facts)
        if self.limit < 1:
            raise ValueError("Invalid memory limit")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS facts(
                id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, source TEXT,
                created REAL, trust TEXT, expires REAL DEFAULT NULL)""")
            db.execute("CREATE TABLE IF NOT EXISTS metadata(epoch INTEGER)")
            if not db.execute("SELECT 1 FROM metadata").fetchone():
                records = []
                if self.legacy.exists():
                    for line in self.legacy.read_text(encoding="utf-8").splitlines():
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        if not isinstance(obj["text"], str) or not obj["text"].strip():
                            raise ValueError("Invalid memory entry. Import cancelled.")
                        records.append((obj["text"], str(obj.get("source","")),float(obj.get("created_at") or 0),str(obj.get("trust",""))))
                db.executemany("INSERT INTO facts(text,source,created,trust) VALUES(?,?,?,?)",records)
                if db.execute("SELECT count(*) FROM facts").fetchone()[0] != len(records):
                    raise ValueError("Memory count mismatch")
                db.execute("INSERT INTO metadata VALUES(0)")
                db.execute("CREATE TABLE rollback(original BLOB)")
                if records:
                    import hashlib
                    db.execute("INSERT INTO rollback VALUES(?)",(hashlib.sha256(self.legacy.read_bytes()).digest(),))
        self.path.chmod(0o600)

    @contextmanager
    def transaction(self):
        with _cross_process_lock(Path(str(self.legacy)+".lock")), closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db

    def invalidate(self, db):
        original = db.execute("SELECT original FROM rollback").fetchone()
        if original and self.legacy.exists():
            import hashlib
            if hashlib.sha256(self.legacy.read_bytes()).digest() != original[0]:
                raise ValueError("Legacy memory changed after import. Review it before deleting.")
            self.legacy.unlink()
        db.execute("DELETE FROM rollback")
        db.execute("UPDATE metadata SET epoch=epoch+1")

    def expire(self, db):
        if db.execute("DELETE FROM facts WHERE expires<=?",(time.time(),)).rowcount:
            self.invalidate(db)

    def epoch(self):
        with self.transaction() as db:
            self.expire(db)
            return db.execute("SELECT epoch FROM metadata").fetchone()[0]

    def add(self,text,source="",trust="",expected_epoch=None):
        text=text.strip()
        if not text:
            return False
        with self.transaction() as db:
            self.expire(db)
            if expected_epoch is not None and db.execute("SELECT epoch FROM metadata").fetchone()[0]!=expected_epoch:
                return False
            if any(t.casefold()==text.casefold() for (t,) in db.execute("SELECT text FROM facts")):
                return False
            if db.execute("SELECT count(*) FROM facts").fetchone()[0] >= self.limit and db.execute("SELECT 1 FROM rollback").fetchone():
                return False
            db.execute("INSERT INTO facts(text,source,created,trust) VALUES(?,?,?,?)",(text,source,time.time(),trust))
            if db.execute("DELETE FROM facts WHERE id NOT IN (SELECT id FROM facts ORDER BY id DESC LIMIT ?)",(self.limit,)).rowcount:
                self.invalidate(db)
            return True

    def rows(self):
        with self.transaction() as db:
            self.expire(db)
            return db.execute("SELECT id,text,source,created,trust,expires FROM facts ORDER BY id").fetchall()

    def list(self):
        return [Fact(*row[1:5]) for row in self.rows()]

    def count(self):
        return len(self.rows())

    def clear(self):
        with self.transaction() as db:
            self.invalidate(db)
            return db.execute("DELETE FROM facts").rowcount

    def revise(self, key, expected, replacement=None, days=None, trust=TRUST_TRUSTED):
        with self.transaction() as db:
            self.expire(db)
            if replacement is None:
                changed=db.execute("DELETE FROM facts WHERE id=? AND text=?",(key,expected)).rowcount
            else:
                if not replacement.strip() or (days is not None and days<=0):
                    raise ValueError("Enter a fact and positive expiry days")
                expiry=time.time()+days*86400 if days else None
                changed=db.execute("UPDATE facts SET text=?,trust=?,source='reviewed',expires=? WHERE id=? AND text=?",
                                   (replacement.strip(),trust,expiry,key,expected)).rowcount
            if changed:
                self.invalidate(db)
            return bool(changed)

    def promote_reviewed(self,index,expected_text):
        rows=self.rows()
        return 0<=index<len(rows) and self.revise(rows[index][0],expected_text,expected_text)

    def set_trust(self,index,trust):
        rows=self.rows()
        return 0<=index<len(rows) and self.revise(rows[index][0],rows[index][1],rows[index][1],trust=trust)


def manage(session, command):
    from comrade.control import check
    from comrade.memory.store import create_fact_store
    config = session.config.memory
    if not config.enabled:
        return "Memory is off."
    store = create_fact_store(config.backend, path=config.facts_path, max_facts=config.max_facts)
    _, action, value = (command.split(maxsplit=2) + ["", ""])[:3]
    rows = store.rows()
    if action in ("", "list", "find"):
        return "\n".join(f"#{key} · {source} · {trust or 'legacy'}" +
            (f" · expires {time.strftime('%Y-%m-%d',time.localtime(exp))}" if exp else "") + f"\n{text}"
            for key,text,source,_,trust,exp in rows if value.casefold() in text.casefold()) or "No matching memories."
    if action=="add" and value:
        if not session.confirm("Remember this preference?\n"+value):
            return "No change."
        check()
        return "Saved." if store.add(value,source="user",trust="trusted") else "Duplicate or memory full."
    key, _, extra = value.partition(" ")
    for row in rows:
        if str(row[0])!=key or action not in ("edit","forget","expire","approve"):
            continue
        text=row[1]
        updated = extra if action=="edit" else None if action=="forget" else text
        days = int(extra) if action=="expire" else None
        preview=f"{action.title()} memory #{key}?\n{text}\n{extra}"
        if store.legacy.exists():
            preview+="\nThis also removes the original JSONL rollback copy."
        if not session.confirm(preview):
            return "No change."
        check()
        if not store.revise(row[0], text, updated, days):
            return "Memory changed. Review again."
        session.history.clear()
        return "Memory updated. Previous chat context cleared."
    return "Use /memory list, find TEXT, add TEXT, edit ID TEXT, expire ID DAYS, approve ID or forget ID."
