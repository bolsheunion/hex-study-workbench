"""Evidence is derived from the event history, never from a card selection."""
from __future__ import annotations

import time

from .model import points

DAY = 86400
LEVELS = ["待探索", "已接触", "能辨析", "能解释", "隔日复现", "换题迁移"]
DELAYS = [0, 0, 1, 1, 3, 7]


def verdict(attempt):
    last = attempt["appeals"][-1] if attempt["appeals"] else attempt
    return last["review"]["verdict"]


def visible(q):
    """The grading key and targets stay server-side until help is requested."""
    out = {k: q[k] for k in (
        "id", "rev", "stem", "draft", "chatDraft", "log", "talk", "aids", "void",
        "created", "changed", "difficulty", "kind", "parent", "bank"
    )}
    if "hint" in q["aids"]:
        out["hint"] = q["hint"]
    if "cards" in q["aids"]:
        out["cards"] = q["cards"]
        out["picked"] = q.get("picked", [])
    if "solution" in q["aids"] or q["void"]:
        out["solution"] = q["solution"]
    if q["log"] or "solution" in q["aids"]:
        out["targets"] = q["targets"]
    return out


def brief(q):
    status = "待答"
    if q["void"]:
        status = "已作废"
    elif q["log"]:
        status = {"pass": "通过", "partial": "待补充", "revise": "待订正"}[verdict(q["log"][-1])]
    elif q["draft"]:
        status = "草稿"
    return {"id": q["id"], "stem": q["stem"][:130], "changed": q["changed"],
            "bank": q["bank"], "status": status, "difficulty": q["difficulty"]}


def ledger(course, memories, questions, now=None):
    """Replaying the valid log makes a successful appeal reversible and auditable."""
    now = now if now is not None else time.time()
    result = {}
    events = {key: [] for key in points(course)}
    weights = {k: [0, 0] for k in events}
    for q in questions:
        if q["void"]:
            continue
        main = q["targets"][0]
        if q["bank"]:
            for i, key in enumerate(q["targets"]):
                weights[key][int(i > 0)] += 1
        for entry in q["log"]:
            events[main].append((entry["time"], q["id"], verdict(entry), entry["independent"]))

    for key, log in events.items():
        memo = memories.get(key, {})
        level = memo.get("confidence", 0)
        gap, missed, passed, earned, attempts, last = False, False, [], 0, 0, 0
        for t, qid, grade, solo in sorted(log):
            if grade == "void":
                continue
            last = t
            attempts += 1
            if grade != "pass":
                gap, missed, passed = True, missed or earned >= 3 or level == 2, []
                earned = 2 if grade == "partial" else 1
            elif not solo:
                earned = max(earned, 2)
            else:
                gap, missed = False, False
                if not passed or t - passed[-1][0] >= DAY:
                    passed.append((t, qid))
                earned = max(earned, 3)
                if len(passed) >= 2:
                    earned = max(earned, 4)
                if len(passed) >= 3 and len({e[1] for e in passed}) >= 2:
                    earned = 5
        level = max(level, earned)
        due = last + DELAYS[level] * DAY if attempts else None
        result[key] = {
            "level": level, "label": LEVELS[level], "gap": gap, "surprise": missed,
            "due": bool(due and due <= now), "next": due, "tries": attempts,
            "solo": len(passed), "main": weights[key][0], "related": weights[key][1],
        }
    return result
