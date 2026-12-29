import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from workbench.model import InputError, check_course, check_review, points
from workbench.records import DAY, ledger
from workbench.service import Service, chapter_input
from workbench.store import Store, make_question, seed


class Recorder:
    """Explicit test fixture, never used by the app."""
    def __init__(self):
        self.calls = []
        self.answers = {}

    def ask(self, job, task, payload, images=()):
        self.calls.append((task, payload, images))
        out = self.answers[task]
        if isinstance(out, Exception):
            raise out
        return deepcopy(out)


def review(mark="pass", quote="样本有 14 天"):
    return dict(verdict=mark, quote=quote, feedback="分母已给出。", nextStep="结论还需要与另一条件区分。")


class WorkbenchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        self.fake = Recorder()
        self.service = Service(self.store, self.fake)
        self.demo = seed("demo.json")
        self.q = self.store.questions("demo")[0]

    def update(self, action, **data):
        self.q = self.service.call(action, dict(id=self.q["id"], rev=self.q["rev"], **data))
        return self.q

    def test_demo_totals(self):
        out = self.service.call("open", {})
        self.assertEqual(len(out["stats"]), 18)
        self.assertEqual(len(out["items"]), 5)
        self.assertEqual(sum(v["main"] for v in out["stats"].values()), 5)
        self.assertEqual(sum(len(p["terms"]) for p in points(out["course"]).values()), 38)

    def test_independent_course_versions(self):
        self.service.call("memo", dict(key="0.1.0.1", note="private note", confidence=2))
        self.update("draft", draft="personal answer")
        out = self.service.call("export", {})
        self.assertEqual(self.demo, out)
        cid = self.service.call("install", {"course": out})["cid"]
        state = self.service.call("open", {"cid": cid})
        self.assertEqual(state["items"], [])
        self.assertEqual(state["memory"], {})
        self.assertEqual(self.store.question("demo", self.q["id"])["draft"], "personal answer")
        with self.assertRaises(InputError):
            self.store.question(cid, self.q["id"])
        self.assertEqual(self.fake.calls, [])

    def test_delete_checks_title_and_protects_demo(self):
        cid = self.store.install(self.demo)
        for name, title in (("demo", self.demo["title"]), (cid, "other")):
            with self.assertRaises(InputError):
                self.store.remove(name, title)
        self.store.remove(cid, self.demo["title"])
        self.assertEqual(len(self.store.catalog()), 1)

    def test_self_rating_cannot_award_independent_credit(self):
        for rating in (3, -1, True):
            with self.assertRaises(InputError):
                self.service.call("memo", dict(key="0.0.0", confidence=rating))
        self.service.call("memo", dict(key="0.0.0", confidence=2))
        self.service.call("memo", dict(key="0.0.0.0", confidence=1))
        stats = self.service.call("overview", {})["stats"]["0.0.0"]
        self.assertEqual((stats["level"], stats["solo"]), (2, 0))

    def test_invalid_refs_and_unsupported_urls(self):
        point = self.demo["chapters"][0]["topics"][0]["points"][0]
        for refs in ([], [0], [1, 1], [999], [True]):
            point["refs"] = refs
            with self.assertRaises(InputError):
                check_course(self.demo)
        point["refs"] = [1]
        self.demo["sources"][0]["images"] = ["https://example.com/remote.jpg"]
        with self.assertRaises(InputError):
            check_course(self.demo)

    def test_private_page_labels_and_unchecked_images_omitted(self):
        data = dict(sources=[dict(id=3, label="private", text="visible", images=["never send"])],
                    title="test", sendImages=False)
        payload, images, valid = chapter_input(data)
        self.assertEqual(valid, {3})
        self.assertEqual(images, [])
        self.assertNotIn("private", json.dumps(payload))
        self.assertNotIn("never send", json.dumps(payload))
        self.assertEqual(payload["pages"][0]["id"], 3)
        data["sendImages"] = True
        payload, images, _ = chapter_input(data)
        self.assertEqual(payload["pages"][0]["imageNumbers"], [1])
        self.assertEqual(images, ["never send"])

    def test_wrong_page_is_not_renumbered_silently(self):
        self.fake.answers["chapter"] = {"chapter": self.demo["chapters"][0]}
        with self.assertRaises(InputError):
            self.service.call("chapter", dict(title="test", sources=[dict(id=21, text="test")]))

    def test_unsupported_large_inputs(self):
        with self.assertRaises(InputError):
            chapter_input(dict(title="test", sources=[dict(id=1, text="A"*24000), dict(id=2, text="B")]))
        with self.assertRaises(InputError):
            chapter_input(dict(title="test", sources=[dict(id=1, text="")]))

    def test_bank_is_atomic_and_deduplicated(self):
        q = seed("questions.json")[0]
        q["stem"] = "Test"
        with self.assertRaises(InputError):
            self.service.call("bank", {"items": [q, dict(q, targets=["9.1.1"])]})
        self.assertEqual(len(self.store.questions("demo")), 5)
        out = self.service.call("bank", {"items": [q, q]})
        self.assertEqual(out["added"], 1)

    def test_exact_scope_and_hidden_key(self):
        data = dict(scope=["0.1.0"], difficulty="moderate", kind="explain", term=1)
        q = seed("questions.json")[0]
        self.fake.answers["question"] = {"question": q}
        with self.assertRaises(InputError):
            self.service.call("question", data)
        self.fake.answers["question"]["question"]["targets"] = data["scope"]
        out = self.service.call("question", data)
        self.assertEqual(self.fake.calls[-1][1]["focus"]["title"], "归一化")
        for field in ("targets", "hint", "solution", "cards"):
            self.assertNotIn(field, out)
        self.assertEqual(sum(v["main"] for v in self.service.call("overview", {})["stats"].values()), 5)

    def test_stale_revision_never_overwrites_new_answer(self):
        stale = dict(id=self.q["id"], rev=0, draft="other")
        self.update("draft", draft="current")
        with self.assertRaises(InputError):
            self.service.call("draft", stale)
        self.assertEqual(self.update("item")["draft"], "current")

    def test_provider_failure_preserves_draft_and_progress(self):
        self.update("draft", draft="样本有 14 天")
        for wrong in (InputError("test"), review(quote="invented")):
            self.fake.answers["review"] = wrong
            with self.assertRaises(InputError):
                self.update("review")
            self.assertEqual(self.update("item")["log"], [])
            self.assertEqual(self.q["draft"], "样本有 14 天")

    def test_only_typed_reasoning_is_sent(self):
        keys = self.q["targets"]
        self.update("assist", aid="cards")
        self.assertTrue(set(keys) <= set(self.q["cards"]))
        self.assertGreater(len(self.q["cards"]), len(keys))
        with self.assertRaises(InputError):
            self.update("review", picked=["x"])
        self.update("draft", draft="样本有 14 天", chatDraft="private")
        self.fake.answers["review"] = review()
        self.update("review", picked=["not a target"])
        self.assertEqual(set(self.fake.calls[-1][1]), {"stem", "solution", "answer"})
        self.assertFalse(self.q["log"][0]["independent"])
        stats = self.service.call("overview", {})["stats"]
        self.assertEqual(stats[keys[0]]["level"], 2)
        self.assertTrue(all(stats[key]["tries"] == 0 for key in keys[1:]))

    def test_followup_and_correction_retain_evidence(self):
        self.update("draft", draft="样本有 14 天", chatDraft="只给提示")
        self.fake.answers["follow"] = {"reply": "分母来自条件。"}
        self.update("follow")
        self.assertEqual(self.q["talk"][0]["question"], "只给提示")
        self.fake.answers["review"] = review("partial")
        self.update("review")
        self.update("draft", draft="订正。样本有 14 天")
        self.fake.answers["review"] = review()
        self.update("review")
        self.assertEqual(len(self.q["log"]), 2)
        self.assertFalse(any(entry["independent"] for entry in self.q["log"]))

    def test_appeal_replays_history(self):
        key = self.q["targets"][0]
        old = self.q["solution"]
        self.update("draft", draft="样本有 14 天")
        self.fake.answers["review"] = review()
        self.update("review")
        self.assertEqual(self.service.call("overview", {})["stats"][key]["level"], 3)
        self.fake.answers["appeal"] = dict(review=review("void"), reason="缺少假设。", solution="无唯一解。")
        self.update("appeal")
        self.assertEqual(self.service.call("overview", {})["stats"][key]["tries"], 0)
        self.assertEqual(self.q["log"][0]["appeals"][0]["oldSolution"], old)
        self.assertTrue(self.q["void"])
        self.fake.answers["appeal"]["review"] = review("partial")
        self.update("appeal")
        self.assertFalse(self.q["void"])
        self.assertEqual(self.service.call("overview", {})["stats"][key]["level"], 2)
        self.assertEqual(self.q["log"][0]["review"]["verdict"], "pass")

    def test_empty_quote_is_rejected(self):
        with self.assertRaises(InputError):
            check_review(review(quote=" "), "example")


class ProgressTest(unittest.TestCase):
    def test_delays_and_recovery_after_error(self):
        course = seed("demo.json")
        key = "0.1.0"
        attempts = []

        def attempt(day, result="pass"):
            q = make_question(dict(targets=[key]), "basic", "test")
            q["log"] = [dict(time=DAY*(day+10), independent=True, review=review(result), appeals=[])]
            attempts.append(q)
            return ledger(course, {}, attempts, now=DAY*(day+10))[key]

        self.assertEqual(attempt(0)["level"], 3)
        self.assertEqual(attempt(0.9)["level"], 3)
        self.assertEqual(attempt(1)["level"], 4)
        self.assertEqual(attempt(2)["level"], 5)
        self.assertTrue(attempt(4, "revise")["surprise"])
        self.assertTrue(attempts[0]["log"][0]["independent"])
        self.assertEqual(attempt(5)["level"], 3)


if __name__ == "__main__":
    unittest.main()
