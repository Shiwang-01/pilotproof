"""SQLite record of what was signed and what was sent. Signed rows are never updated, only added to."""
import json
import sqlite3
import time
from pathlib import Path

class AlreadySigned(Exception):
    pass


DB = Path(__file__).resolve().parent.parent / "data" / "pilotproof.db"

SCHEMA = """
create table if not exists signatures (
  id integer primary key, pilot text, week integer, kind text, parent text,
  record text, page text, draft text, fingerprint text unique, signed_at real);
create table if not exists sends (
  id integer primary key, pilot text, week integer, fingerprint text, sent_at real);
create table if not exists evidence (
  id integer primary key, pilot text, week integer, folder text, added_at real);
"""


def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def _row(r):
    if not r:
        return None
    d = dict(r)
    for k in ("record", "page"):
        if d.get(k):
            d[k] = json.loads(d[k])
    return d


def signature(pid, week, kind="page"):
    with db() as c:
        return _row(c.execute("select * from signatures where pilot=? and week=? and kind=? order by id desc limit 1",
                              (pid, week, kind)).fetchone())


def latest(pid, kind):
    with db() as c:
        return _row(c.execute("select * from signatures where pilot=? and kind=? order by id desc limit 1", (pid, kind)).fetchone())


def add_signature(pid, week, kind, record, page, draft, fingerprint, parent=None):
    with db() as c:
        c.execute("begin immediate")
        if c.execute("select 1 from signatures where pilot=? and week=? and kind=?", (pid, week, kind)).fetchone():
            raise AlreadySigned()
        c.execute("insert into signatures (pilot, week, kind, parent, record, page, draft, fingerprint, signed_at) values (?,?,?,?,?,?,?,?,?)",
                  (pid, week, kind, parent, json.dumps(record, ensure_ascii=False), json.dumps(page, ensure_ascii=False, default=str),
                   draft, fingerprint, time.time()))
    return signature(pid, week, kind)


def add_send(pid, week, fingerprint):
    with db() as c:
        c.execute("begin immediate")
        if c.execute("select 1 from sends where pilot=? and week=? and fingerprint=?", (pid, week, fingerprint)).fetchone():
            return
        c.execute("insert into sends (pilot, week, fingerprint, sent_at) values (?,?,?,?)", (pid, week, fingerprint, time.time()))


def sends(pid, week):
    with db() as c:
        return [dict(r) for r in c.execute("select * from sends where pilot=? and week=? order by id", (pid, week))]


def add_evidence(pid, week, folder):
    with db() as c:
        if not c.execute("select 1 from evidence where pilot=? and week=? and folder=?", (pid, week, folder)).fetchone():
            c.execute("insert into evidence (pilot, week, folder, added_at) values (?,?,?,?)", (pid, week, folder, time.time()))


def evidence(pid, week):
    with db() as c:
        return [dict(r) for r in c.execute("select * from evidence where pilot=? and week=? order by id", (pid, week))]


def reset(pid):
    """Demo only: start the pilot's notebook over."""
    with db() as c:
        for t in ("signatures", "sends", "evidence"):
            c.execute(f"delete from {t} where pilot=?", (pid,))
