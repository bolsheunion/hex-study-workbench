"""One Codex request per local workspace. Browsers can leave and rejoin it."""
from __future__ import annotations

import re
import sqlite3
import threading
import time

from .model import InputError, pack, require, text
from .service import check_draft
from .store import DEMO


class Tasks:
    operations = {"question", "review", "appeal", "follow", "chapter"}

    def __init__(self, service):
        self.service = service
        self.lock = threading.Lock()
        self.current = {}
        self.started = 0.0

    def _info(self):
        if not self.current:
            return {}
        return {"elapsed": int(time.monotonic() - self.started), **self.current}

    def dispatch(self, action, data):
        require(type(data) is dict, "请求格式无效。")
        if action == "task-start":
            return self.begin(data)
        with self.lock:
            t = self.current
            running = t.get("state") in ("running", "stopping", "saving")
            if action == "task-state":
                return self._info()
            if action == "task-seen":
                if not running and data.get("job") == t.get("job"):
                    self.current = {}
                return {}
            if running:
                if action == "cancel" and t["job"] == data.get("job"):
                    if t["state"] == "running":
                        t["state"] = "stopping"
                if action in self.operations:
                    raise InputError("已有一项 Codex 请求正在处理。")
                if action == "set-draft" and t["op"] == "chapter":
                    raise InputError("本章生成期间，建课资料保持只读。")
                if data.get("cid", DEMO) == t["cid"]:
                    require(action != "remove", "这个课程还有任务正在处理。")
                    if t["op"] in ("review", "follow", "appeal") and t["item"] == data.get("id"):
                        require(action not in ("draft", "assist"), "这道题正在处理，草稿已保留。")
        return self.service.call(action, data)

    def begin(self, data):
        job = text(data.get("job"), 64, field="任务号")
        op = text(data.get("op"), 24, field="任务类型")
        require(re.fullmatch(r"[a-f0-9-]{16,64}", job), "请求编号无效。")
        require(op in self.operations, "未识别的任务。")
        cid = text(data.get("cid", DEMO), 64, field="课程编号")
        item = text(data.get("parent" if op == "question" else "id", ""), 64, empty=True)
        with self.lock:
            if self.current.get("job") == job:
                return self._info()
            require(self.current.get("state") not in ("running", "stopping", "saving"),
                    "已有一项 Codex 请求正在处理。")
            self.started = time.monotonic()
            self.current = {"job": job, "op": op, "cid": cid, "item": item, "state": "running"}
            worker = threading.Thread(target=self._run, args=(op, {**data, "cid": cid, "job": job}),
                                      daemon=True)
            try:
                worker.start()
            except Exception:
                self.current = {}
                raise
            return self._info()

    def _commit(self):
        # A caller may cancel while the model is starting or returning its last bytes.
        with self.lock:
            require(self.current["state"] != "stopping", "本次请求已取消，原稿已保留。")
            self.current["state"] = "saving"

    def _run(self, op, data):
        result = {}
        try:
            if op == "chapter":
                store = self.service.store
                draft = store.meta("draft")
                require(draft, "建课草稿尚未保存。")
                before = pack(draft)
                chapter = self.service.call(op, data)
                draft["chapters"].append(chapter)
                draft["selection"] = draft["heading"] = ""
                check_draft(draft)
                self._commit()
                store.replace_draft(before, draft)
                result["chapter"] = len(draft["chapters"]) - 1
            else:
                q = self.service.call(op, data, before_write=self._commit)
                result["result"] = q["id"]
        except InputError as exc:
            result["error"] = str(exc)
        except sqlite3.Error:
            result["error"] = "本机存档读写失败，请检查磁盘和权限。"
        except Exception:
            result["error"] = "本次操作没有完成，已保存的原稿仍然保留。"
        with self.lock:
            if self.current["state"] == "stopping":
                result = {"state": "cancelled", "error": "本次请求已取消，原稿已保留。"}
            else:
                result["state"] = "failed" if "error" in result else "done"
            self.current.update(result, elapsed=int(time.monotonic() - self.started))

    def stop(self):
        with self.lock:
            if self.current.get("state") == "running":
                self.current["state"] = "stopping"
        self.service.engine.cancel()
