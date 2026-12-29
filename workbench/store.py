"""One SQLite database per local profile. Short transactions, no lock during model calls."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from .model import ROOT, check_course, pack, require

DEMO = "demo"


def new_id():
    return uuid.uuid4().hex


def default_path():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "HexStudy"


def seed(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def make_question(data, difficulty, kind, parent="", bank=False):
    now = time.time()
    return dict(data, id=new_id(), rev=0, draft="", chatDraft="", aids=[], log=[], talk=[],
                void=False, created=now, changed=now, parent=parent, bank=bank,
                difficulty=difficulty, kind=kind)


class Store:
    def __init__(self, directory):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = directory / "study.sqlite3"
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS courses (
                  id TEXT PRIMARY KEY, title TEXT, data TEXT, created REAL);
                CREATE TABLE IF NOT EXISTS images (
                  cid TEXT REFERENCES courses(id) ON DELETE CASCADE, page INTEGER, data TEXT,
                  PRIMARY KEY(cid,page));
                CREATE TABLE IF NOT EXISTS memory (
                  cid TEXT REFERENCES courses(id) ON DELETE CASCADE, point TEXT, data TEXT,
                  PRIMARY KEY(cid,point));
                CREATE TABLE IF NOT EXISTS questions (
                  id TEXT PRIMARY KEY, cid TEXT REFERENCES courses(id) ON DELETE CASCADE,
                  rev INTEGER, changed REAL, data TEXT);
                CREATE INDEX IF NOT EXISTS by_course ON questions(cid, changed DESC);
                CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, data TEXT);
            """)
            if not db.execute("SELECT 1 FROM courses WHERE id=?", (DEMO,)).fetchone():
                course = check_course(seed("demo.json"))
                self._insert(db, course, DEMO)
                for q in seed("questions.json"):
                    from .model import check_question, points
                    check_question(q, points(course))
                    self._add(db, DEMO, make_question(q, "示例", "原题", bank=True))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db

    @staticmethod
    def _insert(db, course, cid):
        sources = [dict(p, images=[]) for p in course["sources"]]
        db.execute("INSERT INTO courses VALUES (?,?,?,?)",
                   (cid, course["title"], pack(dict(course, sources=sources)), time.time()))
        db.executemany("INSERT INTO images VALUES (?,?,?)",
                       [(cid, k, pack(p["images"])) for k, p in enumerate(course["sources"], 1)
                        if p["images"]])

    def install(self, course):
        cid = new_id()
        with self.connect() as db:
            self._insert(db, check_course(course), cid)
        return cid

    def remove(self, cid, title):
        require(cid != DEMO, "示例课为内置课程。")
        with self.connect() as db:
            r = db.execute("DELETE FROM courses WHERE id=? AND title=?", (cid, title))
            require(r.rowcount == 1, "课程名不匹配。")
            db.execute("DELETE FROM meta WHERE key=?", ("tabs:" + cid,))

    def catalog(self):
        with self.connect() as db:
            return [{"id": k, "title": v} for k, v in
                    db.execute("SELECT id,title FROM courses ORDER BY created DESC")]

    def course(self, cid, images=False):
        with self.connect() as db:
            row = db.execute("SELECT data FROM courses WHERE id=?", (cid,)).fetchone()
            require(row, "课程不存在，请重新选择。")
            data = json.loads(row[0])
            if images:
                for p, src in db.execute("SELECT page,data FROM images WHERE cid=?", (cid,)):
                    data["sources"][p-1]["images"] = json.loads(src)
            return data

    def figures(self, cid, page):
        with self.connect() as db:
            item = db.execute("SELECT data FROM images WHERE cid=? AND page=?", (cid, page)).fetchone()
            return json.loads(item[0]) if item else []

    def meta(self, key, fallback=None):
        with self.connect() as db:
            row = db.execute("SELECT data FROM meta WHERE key=?", (key,)).fetchone()
            return json.loads(row[0]) if row else fallback

    def set_meta(self, key, value):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, pack(value)))

    def replace_draft(self, before, draft):
        with self.connect() as db:
            saved = db.execute("UPDATE meta SET data=? WHERE key='draft' AND data=?", (pack(draft), before))
            require(saved.rowcount == 1, "建课材料已经改变，本次生成没有覆盖新草稿。")

    def memories(self, cid):
        with self.connect() as db:
            return {k: json.loads(v) for k, v in
                    db.execute("SELECT point,data FROM memory WHERE cid=?", (cid,))}

    def memo(self, cid, key, data):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO memory VALUES (?,?,?)", (cid, key, pack(data)))

    def questions(self, cid):
        with self.connect() as db:
            return [json.loads(v) for (v,) in
                    db.execute("SELECT data FROM questions WHERE cid=? ORDER BY changed DESC", (cid,))]

    def question(self, cid, qid, rev=None):
        with self.connect() as db:
            row = db.execute("SELECT data,rev FROM questions WHERE id=? AND cid=?", (qid, cid)).fetchone()
            require(row, "题目不存在。")
            require(rev is None or row[1] == rev, "这道题在另一页面有更新，请重新打开后再试。")
            return json.loads(row[0])

    @staticmethod
    def _add(db, cid, q):
        db.execute("INSERT INTO questions VALUES (?,?,?,?,?)", (q["id"], cid, 0, q["changed"], pack(q)))

    def add_questions(self, cid, items):
        with self.connect() as db:
            for q in items:
                self._add(db, cid, q)

    def update(self, cid, q):
        before = q["rev"]
        q["rev"] += 1
        q["changed"] = time.time()
        with self.connect() as db:
            r = db.execute("UPDATE questions SET rev=?,changed=?,data=? WHERE id=? AND cid=? AND rev=?",
                           (q["rev"], q["changed"], pack(q), q["id"], cid, before))
            require(r.rowcount == 1, "作答已更新，当前结果未覆盖新内容，请重新打开。")
