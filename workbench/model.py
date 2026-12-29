"""Course interchange format, Codex output contracts and local validation."""
from __future__ import annotations

import base64
import binascii
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMAT = "hex-study/v1"
MAX_BODY = 64 * 1024 * 1024
MAX_COURSE = 48 * 1024 * 1024
MAX_PAGES = 600
MAX_CHARS = 24000


class InputError(ValueError):
    """Only these messages may cross the local API boundary."""


def require(condition, message):
    if not condition:
        raise InputError(message)


def pack(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def text(value, limit=2000, *, empty=False, field="内容"):
    require(isinstance(value, str), f"{field}需要使用文本。")
    value = value.strip()
    require((empty or value) and len(value) <= limit and "\0" not in value,
            f"{field}为空、过长或含无效字符，长度上限为 {limit}。")
    return value


def array(value, limit, *, minimum=0, field="列表"):
    require(isinstance(value, list) and minimum <= len(value) <= limit,
            f"{field}应有 {minimum} 至 {limit} 项。")
    return value


def obj(**props):
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


def many(schema):
    return {"type": "array", "items": schema}


S = {"type": "string"}
I = {"type": "integer"}
TERM = obj(title=S, definition=S)
POINT = obj(title=S, explanation=S, formula=S, symbols=S, derivation=S,
            example=S, limits=S, question=S, answer=S, terms=many(TERM),
            refs=many(I), links=many(S))
TOPIC = obj(title=S, summary=S, points=many(POINT))
CHAPTER = obj(title=S, summary=S, topics=many(TOPIC))
PAGE = obj(label=S, text=S, images=many(S))
COURSE = obj(format=S, title=S, chapters=many(CHAPTER), sources=many(PAGE))
QUESTION = obj(stem=S, hint=S, solution=S, targets=many(S))
VERDICT = {"type": "string", "enum": ["pass", "partial", "revise", "void"]}
REVIEW = obj(verdict=VERDICT, quote=S, feedback=S, nextStep=S)
SCHEMAS = {
    "chapter": obj(issue=S, chapter=CHAPTER),
    "question": obj(issue=S, question=QUESTION),
    "review": REVIEW,
    "appeal": obj(review=REVIEW, solution=S, reason=S),
    "follow": obj(reply=S),
}


def check_shape(value, schema, loc="课程"):
    kind = schema["type"]
    if kind == "object":
        require(type(value) is dict and value.keys() == schema["properties"].keys(),
                f"{loc} 的字段与格式不符。")
        for k, sub in schema["properties"].items():
            check_shape(value[k], sub, f"{loc}.{k}")
    elif kind == "array":
        require(type(value) is list and len(value) <= MAX_PAGES, f"{loc} 列表无效或过长。")
        for i, child in enumerate(value):
            check_shape(child, schema["items"], f"{loc}[{i}]")
    elif kind == "integer":
        require(type(value) is int, f"{loc} 必须是整数。")
    else:
        require(type(value) is str and value in schema.get("enum", (value,)), f"{loc} 文本无效。")


def image_bytes(url):
    for mime, signature in (("jpeg", b"\xff\xd8\xff"), ("png", b"\x89PNG\r\n\x1a\n")):
        prefix = "data:image/" + mime + ";base64,"
        if type(url) is str and url.startswith(prefix) and len(url) <= 2400000:
            try:
                raw = base64.b64decode(url[len(prefix):], validate=True)
            except (ValueError, binascii.Error):
                break
            if raw.startswith(signature):
                return raw
    raise InputError("原图仅支持有效的 JPEG 或 PNG，单张上限约 1.7 MB。")


def check_page(page):
    check_shape(page, PAGE, "资料页")
    text(page["label"], 200, field="资料页标题")
    text(page["text"], MAX_CHARS, empty=True, field="单页文字")
    for image in array(page["images"], 4, field="单页图例"):
        image_bytes(image)


def check_chapter(chapter, allowed):
    check_shape(chapter, CHAPTER, "章节")
    text(chapter["title"], 100, field="章标题")
    text(chapter["summary"], 4000, field="章概述")
    for topic in array(chapter["topics"], 36, minimum=1, field="节"):
        text(topic["title"], 100, field="节标题")
        text(topic["summary"], 4000, field="节概述")
        for point in array(topic["points"], 36, minimum=1, field="知识点"):
            text(point["title"], 100, field="知识点标题")
            for field in ("explanation", "formula", "symbols", "derivation", "example",
                          "limits", "question", "answer"):
                text(point[field], 6000, empty=field in ("formula", "symbols"), field=field)
            if point["formula"].strip():
                text(point["symbols"], 6000, field="公式中的变量")
            for term in array(point["terms"], 24, minimum=1, field="细目"):
                text(term["title"], 100, field="细目标题")
                text(term["definition"], 2000, field="细目解释")
            for link in array(point["links"], 12, field="联想"):
                text(link, 100, field="联想词")
            refs = array(point["refs"], 20, minimum=1, field="来源")
            require(len(refs) == len(set(refs)) and set(refs) <= allowed,
                    "资料编号有重复或超出所选范围，无法核对原文。")
    return chapter


def check_course(course):
    check_shape(course, COURSE)
    require(course["format"] == FORMAT, "课程格式版本无法识别。")
    text(course["title"], 100, field="课程名")
    pages = array(course["sources"], MAX_PAGES, minimum=1, field="资料页")
    for page in pages:
        check_page(page)
    allowed = set(range(1, len(pages) + 1))
    for chapter in array(course["chapters"], 120, minimum=1, field="章"):
        check_chapter(chapter, allowed)
    require(len(points(course)) <= 3200, "单门课程最多 3200 个知识点。")
    require(len(pack(course).encode("utf-8")) <= MAX_COURSE,
            "课程超过 48 MiB。可去掉原图或按单元分别建课。")
    return course


def points(course):
    """Stable, zero-based positions within an immutable course edition."""
    return {f"{i}.{j}.{k}": point
            for i, ch in enumerate(course["chapters"])
            for j, topic in enumerate(ch["topics"])
            for k, point in enumerate(topic["points"])}


def check_question(q, pool):
    check_shape(q, QUESTION, "题目")
    for key in ("stem", "solution", "hint"):
        text(q[key], 9000, field=key)
    ids = array(q["targets"], 3, minimum=1, field="主考与关联点")
    require(len(set(ids)) == len(ids) and set(ids) <= set(pool), "出题范围越界，请重试。")
    return q


def check_review(review, answer):
    check_shape(review, REVIEW, "批阅")
    text(review["feedback"], 6000, field="反馈")
    text(review["nextStep"], 3000, field="下一步")
    quote = text(review["quote"], 1200, empty=review["verdict"] == "void", field="作答引文")
    require(quote in answer, "批阅引用与原答不符，原答已保留，可重试。")
    return review
