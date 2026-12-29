"""Navigation and background tasks, with no Codex account or external network."""
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path

from workbench.model import InputError
from workbench.service import Service
from workbench.store import Store, seed
from workbench.tasks import Tasks


class Gate:
    """A simulated late response even if cancellation has already been requested."""

    def __init__(self):
        self.calls = []
        self.started = threading.Event()
        self.release = threading.Event()
        self.error = None

    def probe(self):
        return {"ok": True, "message": "test fixture"}

    def ask(self, job, task, payload, images=()):
        self.calls.append((task, payload))
        self.started.set()
        if not self.release.wait(30):
            raise InputError("test timeout")
        self.release.clear()
        if self.error:
            raise self.error
        if task == "question":
            q = seed("questions.json")[0]
            q.update(stem="现场练习 · 已生成", targets=[payload["context"][0]["id"]])
            return {"question": q}
        if task == "chapter":
            ch = seed("demo.json")["chapters"][0]
            for topic in ch["topics"]:
                for point in topic["points"]:
                    point["refs"] = [payload["pages"][0]["id"]]
            return {"chapter": ch}
        if task == "follow":
            return {"reply": "追问已答复"}
        review = dict(verdict="pass", quote=payload["answer"][:20],
                      feedback="已核对原稿", nextStep="下一步")
        if task == "appeal":
            return dict(review=review, reason="已复核", solution=payload["solution"])
        return review

    def cancel(self, job=None):
        self.release.set()


class TaskTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Store(Path(temp.name))
        self.gate = Gate()
        self.tasks = Tasks(Service(self.db, self.gate))
        self.call = self.tasks.dispatch
        self.first, self.second = self.db.questions("demo")[:2]
        self.job = str(uuid.uuid4())
        self.addCleanup(self.finish)

    def finish(self):
        self.gate.release.set()
        until = time.monotonic() + 5
        while time.monotonic() < until:
            state = self.call("task-state", {})
            if state.get("state") not in ("running", "stopping", "saving"):
                return state
            time.sleep(.01)
        self.fail("background task did not finish")

    def begin_review(self):
        q = self.call("draft", dict(id=self.first["id"], rev=0, draft="独立作答", chatDraft="追问草稿"))
        data = dict(op="review", job=self.job, id=q["id"], rev=q["rev"])
        initial = self.call("task-start", data)
        self.assertTrue(self.gate.started.wait(3))
        self.assertEqual(initial["state"], "running")
        return data

    def test_rejoin_is_idempotent_and_does_not_block_other_pages(self):
        data = self.begin_review()
        for _ in range(2):
            info = self.call("task-start", data)
            self.assertEqual(info["job"], self.job)
            self.assertEqual(set(info), {"job", "cid", "op", "item", "state", "elapsed"})
        self.assertEqual(len(self.gate.calls), 1)
        with self.assertRaises(InputError):
            self.call("task-start", dict(data, job=str(uuid.uuid4())))
        for action in ("draft", "assist"):
            with self.assertRaises(InputError):
                self.call(action, dict(data, draft="different", aid="cards"))
        self.call("memo", dict(key="0.0.0", note="地图笔记", confidence=1))
        self.call("draft", dict(id=self.second["id"], rev=0, draft="第二题"))
        other = self.db.install(seed("demo.json"))
        self.call("open", {"cid": other})
        result = self.finish()
        self.assertEqual(result["state"], "done")
        self.assertEqual(result["result"], self.first["id"])
        self.assertEqual(self.db.question("demo", self.second["id"])["draft"], "第二题")
        q = self.db.question("demo", self.first["id"])
        self.assertEqual(q["log"][0]["answer"], "独立作答")
        self.assertEqual(q["chatDraft"], "追问草稿")
        self.assertEqual(self.db.memories("demo")["0.0.0"]["note"], "地图笔记")
        self.assertEqual(self.db.questions(other), [])
        self.assertEqual(set(self.gate.calls[0][1]), {"answer", "stem", "solution"})
        self.call("task-seen", {"job": "wrong"})
        self.assertEqual(self.call("task-state", {}), result)
        self.call("task-seen", data)
        self.assertEqual(self.call("task-state", {}), {})

    def test_picks_are_question_local_and_not_sent_for_review(self):
        q = self.call("assist", dict(id=self.first["id"], rev=0, aid="cards"))
        choice = q["cards"][:2]
        data = dict(id=q["id"], rev=q["rev"], draft="手打原答")
        with self.assertRaises(InputError):
            self.call("draft", dict(data, picked=["unknown"]))
        q = self.call("draft", dict(data, picked=choice))
        self.call("task-start", dict(op="review", job=self.job, id=q["id"], rev=q["rev"]))
        self.assertEqual(self.finish()["state"], "done")
        self.assertEqual(self.call("item", {"id": q["id"]})["picked"], choice)
        self.assertEqual(set(self.gate.calls[0][1]), {"answer", "stem", "solution"})

    def test_cancel_and_late_reply(self):
        self.begin_review()
        self.call("cancel", {"job": self.job})
        self.assertEqual(self.finish()["state"], "cancelled")
        q = self.db.question("demo", self.first["id"])
        self.assertEqual(q["draft"], "独立作答")
        self.assertFalse(q["log"])

    def test_error_preserves_draft(self):
        self.gate.error = InputError("invalid quote")
        self.begin_review()
        self.assertEqual(self.finish()["error"], "invalid quote")
        self.assertEqual(self.db.question("demo", self.first["id"])["draft"], "独立作答")

    def test_generation_cannot_cross_courses(self):
        demo = seed("demo.json")
        other = self.db.install(demo)
        self.call("task-start", dict(op="question", job=self.job, cid=other,
                                     scope=["0.1.0"], difficulty="test", kind="test"))
        self.assertTrue(self.gate.started.wait(3))
        with self.assertRaises(InputError):
            self.call("remove", dict(cid=other, title=demo["title"]))
        self.call("open", {"cid": "demo"})
        item = self.finish()
        self.assertEqual(self.db.question(other, item["result"])["targets"], ["0.1.0"])
        self.assertEqual(len(self.db.questions("demo")), 5)

    def begin_chapter(self):
        page = dict(label="样例", text="一页原文", images=[])
        draft = dict(title="新课", heading="第一章", instructions="", selection="1", pages=[page], chapters=[])
        self.call("set-draft", {"draft": draft})
        self.call("task-start", dict(op="chapter", job=self.job, title="新课",
                                     sources=[dict(id=1, text=page["text"])], sendImages=False))
        self.assertTrue(self.gate.started.wait(3))
        return draft

    def test_chapter_is_stored_without_waiting_for_browser(self):
        self.begin_chapter()
        with self.assertRaises(InputError):
            self.call("set-draft", {"draft": None})
        self.call("open", {})
        self.assertEqual(self.finish()["chapter"], 0)
        saved = self.call("get-draft", {})["draft"]
        self.assertEqual(len(saved["chapters"]), 1)
        self.assertEqual(saved["selection"], "")

    def test_stale_chapter_does_not_replace_newer_materials(self):
        draft = self.begin_chapter()
        self.db.set_meta("draft", dict(draft, title="新资料"))
        self.assertEqual(self.finish()["state"], "failed")
        self.assertEqual(self.db.meta("draft")["title"], "新资料")

    def test_private_bookmarks_survive_restart_and_match_course(self):
        demo = seed("demo.json")
        other = self.db.install(demo)
        tabs = {"last": "practice", "plan": {"instructions": "不随课程导出"}}
        self.call("save-tabs", dict(cid=other, tabs=tabs))
        reopened = Service(Store(self.db.path.parent), self.gate)
        self.assertEqual(reopened.call("open", {"cid": other})["tabs"], tabs)
        self.assertEqual(reopened.call("open", {})["tabs"], {})
        self.assertNotIn("tabs", self.call("export", {"cid": other}))
        self.call("remove", {"cid": other, "title": demo["title"]})
        self.assertIsNone(self.db.meta("tabs:" + other))
        with self.assertRaises(InputError):
            self.call("save-tabs", dict(cid=other, tabs=tabs))
