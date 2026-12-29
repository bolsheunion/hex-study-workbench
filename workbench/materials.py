"""Read a single user-selected file. No disk extraction, Office automation or remote embeds."""
from __future__ import annotations

import base64
import io
import posixpath
import re
import threading
import zipfile
from contextlib import closing
from pathlib import PurePosixPath
from xml.etree import ElementTree as ET

from .model import MAX_CHARS, MAX_PAGES, InputError, check_page, pack, require, text

FILE_LIMIT = 32 * 1024 * 1024
BATCH_LIMIT = 36 * 1024 * 1024
PDF_LOCK = threading.Lock()  # PDFium is not thread-safe.
INSTALL = "图例和 PDF 解析需要可选组件，请按 README 安装 requirements.txt 后重启。"


def features():
    try:
        from PIL import Image  # noqa: F401
    except (ImportError, OSError):
        return {"figures": False, "pdf": False}
    try:
        import pypdfium2  # noqa: F401
    except (ImportError, OSError):
        return {"figures": True, "pdf": False}
    return {"figures": True, "pdf": True}


def jpeg(im):
    require(0 < im.width * im.height <= 24000000, "图片像素过大，可选择只提取文字。")
    im.thumbnail((1400, 1400))
    if im.mode in ("RGBA", "LA", "P"):
        from PIL import Image
        rgba = im.convert("RGBA")
        im = Image.new("RGB", im.size, "white")
        im.paste(rgba, mask=rgba.getchannel("A"))
    out = io.BytesIO()
    im.convert("RGB").save(out, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def page(label, body, images=()):
    return {"label": label[:200], "text": body.strip(), "images": list(images)}


def sections(label, content):
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    first = 1
    buf = []
    size = 0
    for i, line in enumerate(lines, 1):
        require(len(line) <= MAX_CHARS, "单行超出 24000 字符，可分段后重试。")
        if buf and (size + len(line) > 5200 or re.match(r"^#{1,3}\s+\S", line)):
            body = "\n".join(buf).strip()
            if body:
                yield page(f"{label} · L{first}–{i-1}", body)
            first, buf, size = i, [], 0
        buf.append(line)
        size += len(line) + 1
    if buf and "\n".join(buf).strip():
        yield page(f"{label} · L{first}–{len(lines)}", "\n".join(buf))


def pdf_pages(label, raw, figures):
    import pypdfium2 as pdf
    with PDF_LOCK, closing(pdf.PdfDocument(raw)) as doc:
        require(len(doc) <= MAX_PAGES, "PDF 太长，请按章节拆分。")
        for i in range(len(doc)):
            with closing(doc[i]) as p:
                with closing(p.get_textpage()) as tp:
                    body = tp.get_text_bounded().replace("\r\n", "\n").replace("\0", "")
                images = []
                if figures:
                    w, h = p.get_size()
                    require(0 < w <= 100000 and 0 < h <= 100000, "PDF 页面尺寸异常。")
                    with closing(p.render(scale=min(1400 / max(w, h), 3.0))) as bmp:
                        images.append(jpeg(bmp.to_pil()))
                yield page(f"{label} · p.{i+1}", body, images)


def xml(z, path):
    raw = z.read(path)
    require(len(raw) <= 12 * 1024 * 1024 and b"\x00" not in raw
            and not re.search(br"<!\s*(?:DOCTYPE|ENTITY)", raw, re.I), "Office XML 无效或过大。")
    return ET.fromstring(raw)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def rels(z, source):
    base, fname = posixpath.split(source)
    path = posixpath.join(base, "_rels", fname + ".rels")
    if path not in z.namelist():
        return {}
    result = {}
    for rel in xml(z, path):
        a = rel.attrib
        target = a.get("Target", "")
        if a.get("TargetMode") == "External" or ":" in target or "\\" in target:
            continue
        path = posixpath.normpath(posixpath.join(base, target)).lstrip("/")
        if path in z.namelist() and not path.startswith("../"):
            result[a.get("Id")] = path
    return result


def paragraphs(root):
    for p in root.iter():
        if local(p.tag) == "p":
            value = "".join((x.text or "") if local(x.tag) == "t" else "\n"
                            for x in p.iter() if local(x.tag) in ("t", "br")).strip()
            if value:
                yield value


def slide_images(z, source, root, warnings):
    from PIL import Image
    paths = rels(z, source)
    seen = set()
    for node in root.iter():
        if local(node.tag) != "blip":
            continue
        rid = next((v for k, v in node.attrib.items() if local(k) == "embed"), "")
        path = paths.get(rid)
        if not path or path in seen:
            continue
        if len(seen) >= 4:
            warnings.add("每张幻灯片最多取前四张内嵌位图，更多图例可先导出为 PDF。")
            break
        seen.add(path)
        try:
            with Image.open(io.BytesIO(z.read(path)), formats=["JPEG", "PNG"]) as image:
                yield jpeg(image)
        except (OSError, ValueError, Image.DecompressionBombError):
            warnings.add("部分图形未提取，复杂版面和矢量图可先导出为 PDF。")


def office(label, raw, slides, figures, warnings):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        parts = z.infolist()
        require(len(parts) <= 6000 and sum(p.file_size for p in parts) <= 120 * 1024 * 1024
                and all(p.file_size <= FILE_LIMIT and not p.flag_bits & 1 for p in parts),
                "Office 文件已加密或解压后过大，请按章节拆分。")
        if not slides:
            body = list(paragraphs(xml(z, "word/document.xml")))
            if figures:
                warnings.add("DOCX 仅读正文，图文版面可通过 PDF 导入。")
            yield from sections(label + " · 正文段落", "\n".join(body))
            return
        source = "ppt/presentation.xml"
        paths = rels(z, source)
        ordered = []
        for e in xml(z, source).iter():
            if local(e.tag) == "sldId":
                rid = next((v for k, v in e.attrib.items() if k.endswith("}id")), "")
                path = paths.get(rid, "")
                require(path.startswith("ppt/slides/"), "幻灯片目录与页面不匹配。")
                ordered.append(path)
        for i, path in enumerate(ordered, 1):
            root = xml(z, path)
            images = slide_images(z, path, root, warnings) if figures else ()
            yield page(f"{label} · 幻灯片 {i}", "\n".join(paragraphs(root)), images)


def read_document(name, raw, figures=False):
    require(type(figures) is bool and 0 < len(raw) <= FILE_LIMIT, "请选择 32 MiB 以内的非空文件。")
    name = PurePosixPath(text(name, 240, field="文件名").replace("\\", "/")).name[:180]
    ext = PurePosixPath(name).suffix.lower()
    warnings = set()
    require(ext in {".md", ".txt", ".pdf", ".pptx", ".docx"}, "支持 MD、TXT、PDF、PPTX 和 DOCX。")
    if ext == ".pdf":
        require(features()["pdf"], INSTALL)
    if ext == ".pptx" and figures:
        require(features()["figures"], INSTALL)
    try:
        if ext in (".md", ".txt"):
            stream = sections(name, raw.decode("utf-8-sig"))
        elif ext == ".pdf":
            stream = pdf_pages(name, raw, figures)
        else:
            stream = office(name, raw, ext == ".pptx", figures, warnings)
        out, size = [], 0
        for item in stream:
            require(len(out) < MAX_PAGES, "资料页过多，请按章节拆分。")
            check_page(item)
            size += len(pack(item).encode("utf-8"))
            require(size <= BATCH_LIMIT, "本批图文超过 36 MiB。可拆分资料或取消提取图例。")
            if not item["text"]:
                warnings.add("存在空白或扫描页，建课前可补写文字或选择附图。")
            out.append(item)
        require(out, "资料中没有可提取的正文。")
        return {"pages": out, "warnings": sorted(warnings)}
    except InputError:
        raise
    except UnicodeDecodeError as exc:
        raise InputError("文本需要另存为 UTF-8。") from exc
    except Exception as exc:
        raise InputError("无法解析该文件，请检查格式、加密状态或导出 PDF 后重试。") from exc
