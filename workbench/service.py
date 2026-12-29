"""Operations shared by the UI, tests and command-line workflow."""
from __future__ import annotations

import base64
import random
import time

from .codex import Codex
from .materials import features, read_document
from .model import (MAX_CHARS, MAX_COURSE, MAX_PAGES, InputError, array, check_chapter,
                    check_page, check_question, check_review, pack, points, require, text)
from .records import brief, ledger, visible
from .store import DEMO, make_question


def chapter_input(data):
    sources = array(data.get("sources"), 80, minimum=1, field="每批页数")
    pages, images, allowed = [], [], set()
    send = data.get("sendImages") is True
    for item in sources:
        require(type(item) is dict, "资料页无效。")
        ref = item.get("id")
        require(type(ref) is int and 1 <= ref <= MAX_PAGES and ref not in allowed, "原页编号无效。")
        allowed.add(ref)
        body = text(item.get("text"), MAX_CHARS, empty=True)
        start = len(images)
        if send:
            images.extend(array(item.get("images"), 4))
        pages.append({"id": ref, "text": body, "imageNumbers": list(range(start+1, len(images)+1))})
    require(len(images) <= 10, "每批最多附 10 张图，请减少页数。")
    chars = sum(len(p["text"]) for p in pages)
    require(chars or images, "这些页面没有文字。可补写文字或勾选附图。")
    require(chars <= MAX_CHARS, "单次最多 24000 字符，可分批生成多章。")
    payload = {"title": text(data.get("title"), 100, field="课程名"),
               "heading": text(data.get("heading", ""), 100, empty=True),
               "instructions": text(data.get("instructions", ""), 1500, empty=True),
               "pages": pages}
    return payload, images, allowed


def check_draft(d):
    require(type(d) is dict and set(d) == {
        "title", "heading", "instructions", "selection", "pages", "chapters"
    }, "草稿格式无效。")
    for k in ("title", "heading", "instructions", "selection"):
        text(d[k], 3000, empty=True)
    for p in array(d["pages"], MAX_PAGES):
        check_page(p)
    for ch in array(d["chapters"], 120):
        check_chapter(ch, set(range(1, len(d["pages"]) + 1)))
    require(len(pack(d).encode()) <= MAX_COURSE, "草稿超过 48 MiB，可分课程导入。")


def learning_context(lookup, keys):
    return [{"id": k, **{f: lookup[k][f] for f in (
        "title", "explanation", "formula", "symbols", "derivation", "example", "limits"
    )}} for k in keys]


def one_key(v, lookup):
    require(type(v) is str and v in lookup, "知识点不在当前课程内。")
    return v


def add_aid(q, name):
    if name not in q["aids"]:
        q["aids"].append(name)


class Service:
    def __init__(self, store, engine=None):
        self.store = store
        self.engine = engine or Codex()

    def call(self, action, data, *, before_write=None):
        require(type(data) is dict, "请求格式无效。")
        db = self.store
        cid = text(data.get("cid", DEMO), 64, field="课程编号")
        job = data.get("job")
        if action == "catalog":
            return {"catalog": db.catalog(), "current": db.meta("current", DEMO),
                    "features": features(), "draft": db.meta("draft") is not None}
        if action == "status":
            return self.engine.probe()
        if action == "cancel":
            self.engine.cancel(text(job, 64, field="任务号"))
            return {}
        if action == "read":
            try:
                raw = base64.b64decode(data.get("file", ""), validate=True)
            except (ValueError, TypeError) as exc:
                raise InputError("无法读取该文件。") from exc
            return read_document(data.get("name"), raw, data.get("figures", False))
        if action == "get-draft":
            return {"draft": db.meta("draft")}
        if action == "set-draft":
            require("draft" in data, "草稿缺失。")
            if data["draft"] is not None:
                check_draft(data["draft"])
            db.set_meta("draft", data["draft"])
            return {}
        if action == "chapter":
            payload, images, allowed = chapter_input(data)
            reply = self.engine.ask(job, "chapter", payload, images)
            return check_chapter(reply["chapter"], allowed)
        if action == "install":
            return {"cid": db.install(data.get("course"))}
        if action == "export":
            return db.course(cid, images=True)
        if action == "remove":
            db.remove(cid, text(data.get("title"), 100))
            return {}
        if action == "save-tabs":
            tabs = data.get("tabs")
            require(isinstance(tabs, dict) and len(pack(tabs).encode()) <= 262144, "页面位置数据无效。")
            require(any(c["id"] == cid for c in db.catalog()), "课程不存在。")
            db.set_meta("tabs:" + cid, tabs)
            return {}
        if action == "figures":
            ref = data.get("page")
            require(type(ref) is int and 1 <= ref <= MAX_PAGES, "页码无效。")
            return {"images": db.figures(cid, ref)}
        if action in ("item", "draft", "assist", "review", "appeal", "follow"):
            return self.handle_item(action, data, cid, before_write)
        course = db.course(cid)
        lookup = points(course)
        if action == "open":
            db.set_meta("current", cid)
            return {"course": course, "tabs": db.meta("tabs:" + cid, {}), **self.overview(cid, course)}
        if action == "overview":
            return self.overview(cid, course)
        if action == "memo":
            key = text(data.get("key"), 64)
            parts = key.split(".")
            p = one_key(".".join(parts[:3]), lookup)
            if len(parts) != 3:
                require(len(parts) == 4 and parts[3] in map(str, range(len(lookup[p]["terms"]))),
                        "细目编号无效。")
            confidence = data.get("confidence")
            require(type(confidence) is int and 0 <= confidence <= 2, "自评等级无效。")
            memo = {"note": text(data.get("note", ""), 8000, empty=True), "confidence": confidence}
            db.memo(cid, key, memo)
            return memo
        if action == "bank":
            entries = array(data.get("items"), 500, minimum=1, field="原题")
            stems = {q["stem"].strip() for q in db.questions(cid) if q["bank"]}
            added = []
            for q in entries:
                check_question(q, lookup)
                if q["stem"].strip() not in stems:
                    added.append(make_question(q, "题库", "原题", bank=True))
                    stems.add(q["stem"].strip())
            db.add_questions(cid, added)
            return {"added": len(added)}
        if action == "question":
            return self.generate(cid, lookup, data, before_write)
        raise InputError("没有这个操作。")

    def overview(self, cid, course):
        memories = self.store.memories(cid)
        items = self.store.questions(cid)
        return {"memory": memories, "stats": ledger(course, memories, items),
                "items": [brief(q) for q in items]}

    def generate(self, cid, lookup, data, before_write=None):
        parent = text(data.get("parent", ""), 64, empty=True)
        details = text(data.get("instructions", ""), 1500, empty=True)
        focus = ""
        previous = None
        if parent:
            old = self.store.question(cid, parent)
            keys = old["targets"]
            difficulty, kind = old["difficulty"], old["kind"]
            previous = {"stem": old["stem"], "void": old["void"]}
            if old["log"]:
                last = old["log"][-1]
                previous["feedback"] = (last["appeals"] or [last])[-1]["review"]["feedback"]
        else:
            scope = array(data.get("scope"), 3200, minimum=1, field="考查范围")
            keys = list(dict.fromkeys(one_key(k, lookup) for k in scope))
            if len(keys) > 16:
                keys = random.SystemRandom().sample(keys, 16)
            difficulty = text(data.get("difficulty"), 100, field="难度")
            kind = text(data.get("kind"), 100, field="题型")
            if data.get("term") is not None:
                n = data["term"]
                require(len(keys) == 1 and type(n) is int and 0 <= n < len(lookup[keys[0]]["terms"]),
                        "指定细目不在本题范围内。")
                focus = lookup[keys[0]]["terms"][n]
        payload = {"context": learning_context(lookup, keys), "focus": focus, "kind": kind,
                   "difficulty": difficulty, "instructions": details, "previous": previous}
        raw = self.engine.ask(data.get("job"), "question", payload)
        new = make_question(check_question(raw["question"], keys), difficulty, kind, parent)
        if before_write:
            before_write()
        self.store.add_questions(cid, [new])
        return visible(new)

    def handle_item(self, action, data, cid, before_write=None):
        db = self.store
        qid = text(data.get("id"), 64)
        rev = data.get("rev")
        require(action == "item" or type(rev) is int, "缺少题目版本号。")
        q = db.question(cid, qid, rev)
        if action == "item":
            return visible(q)
        if action == "draft":
            q["draft"] = text(data.get("draft"), 12000, empty=True, field="作答")
            q["chatDraft"] = text(data.get("chatDraft", ""), 3000, empty=True, field="追问")
            if "picked" in data:
                chosen = array(data["picked"], 8, field="选卡")
                require(all(type(k) is str and k in q.get("cards", ()) for k in chosen),
                        "选卡不属于这道题。")
                q["picked"] = list(dict.fromkeys(chosen))
        elif action == "assist":
            aid = data.get("aid")
            require(aid in ("hint", "solution", "cards"), "提示类型无效。")
            add_aid(q, aid)
            if aid == "cards" and "cards" not in q:
                rng = random.SystemRandom()
                pool = [k for k in points(db.course(cid)) if k not in q["targets"]]
                q["cards"] = q["targets"] + rng.sample(pool, min(len(pool), 8 - len(q["targets"])))
                rng.shuffle(q["cards"])
        else:
            self.evaluate(q, action, data)
        if before_write:
            before_write()
        db.update(cid, q)
        return visible(q)

    def evaluate(self, q, action, data):
        log = q["log"]
        payload = {"stem": q["stem"], "solution": q["solution"]}
        job = data.get("job")
        if action == "review":
            require(not q["void"], "本题已作废。可申请复核或重出变式。")
            answer = text(q["draft"], 12000, field="解题思路")
            review = self.engine.ask(job, "review", dict(payload, answer=answer))
            check_review(review, answer)
            q["void"] = review["verdict"] == "void"
            log.append({"review": review, "time": time.time(), "answer": answer,
                        "independent": not log and not q["aids"], "appeals": []})
            q["draft"] = ""
        elif action == "appeal":
            require(log, "复核需要至少一条批阅记录。")
            last = log[-1]
            note = text(q["chatDraft"], 3000, empty=True)
            original = (last["appeals"] or [last])[-1]["review"]
            result = self.engine.ask(job, "appeal",
                                     dict(payload, answer=last["answer"], previous=original, note=note))
            check_review(result["review"], last["answer"])
            text(result["reason"], 5000)
            text(result["solution"], 9000)
            last["appeals"].append({"time": time.time(), "review": result["review"], "note": note,
                                    "reason": result["reason"], "oldSolution": q["solution"]})
            q["solution"] = result["solution"]
            q["void"] = result["review"]["verdict"] == "void"
            q["chatDraft"] = ""
        elif action == "follow":
            question = text(q["chatDraft"], 3000, field="追问")
            context = [{"answer": r["answer"], "review": (r["appeals"] or [r])[-1]["review"]}
                       for r in log[-2:]]
            reply = self.engine.ask(job, "follow", dict(payload, question=question, draft=q["draft"],
                                                        attempts=context, chat=q["talk"][-5:]))
            add_aid(q, "follow")
            q["talk"].append({"question": question, "reply": text(reply["reply"], 9000)})
            q["chatDraft"] = ""
