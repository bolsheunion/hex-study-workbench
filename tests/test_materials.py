import io
import unittest
import zipfile

from workbench.materials import features, read_document
from workbench.model import InputError

PR = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def office(items):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as out:
        for name, value in items.items():
            out.writestr(name, value)
    return stream.getvalue()


def test_pdf():
    # Original minimal PDF fixture. No external PDF generator or downloaded content.
    content = b"BT /F1 12 Tf 14 42 Td (Sound speed) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 160 100] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(b"%d 0 obj\n%s\nendobj\n" % (i, obj))
    xref = len(data)
    data.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for pos in offsets:
        data.extend(b"%010d 00000 n \n" % pos)
    data.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % xref)
    return bytes(data)


class MaterialsTest(unittest.TestCase):
    def test_utf8_and_headings(self):
        pages = read_document("folder/lesson.md", "# 章\nA\n## 节\nB".encode("utf-8-sig"))["pages"]
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[1]["label"], "lesson.md · L3–4")
        self.assertEqual(pages[1]["text"], "## 节\nB")

    def test_invalid_material(self):
        for name, content in [("empty.md", b"  "), ("bad.txt", b"\xff"), ("slides.pptx", b"?"),
                              ("unreadable.doc", b"?"), ("bad.pdf", b"not a pdf")]:
            with self.assertRaises(InputError):
                read_document(name, content)

    def test_docx_paragraphs(self):
        raw = office({"word/document.xml":
                      '<document><p><r><t>first</t></r></p><p><t>second</t></p></document>'})
        self.assertEqual(read_document("test.docx", raw)["pages"][0]["text"], "first\nsecond")

    def test_pptx_presentation_order_and_hidden_notes(self):
        raw = office({
            "ppt/presentation.xml": f'<p xmlns:r="{PR}"><sldId r:id="b"/><sldId r:id="a"/></p>',
            "ppt/_rels/presentation.xml.rels":
                '<rels><r Id="a" Target="slides/slide1.xml"/><r Id="b" Target="slides/slide2.xml"/></rels>',
            "ppt/slides/slide1.xml": "<s><p><t>A</t></p></s>",
            "ppt/slides/slide2.xml": "<s><p><t>B</t></p></s>",
            "ppt/notesSlides/notesSlide1.xml": "<n><p><t>notes</t></p></n>",
        })
        result = read_document("course.pptx", raw)
        self.assertEqual([p["text"] for p in result["pages"]], ["B", "A"])

    def test_no_document_types(self):
        with self.assertRaises(InputError):
            read_document("bad.docx", office({"word/document.xml": "<!DOCTYPE x><x/>"}))

    @unittest.skipUnless(features()["pdf"], "optional PDF support")
    def test_pdf_text_and_page_preview(self):
        item = read_document("lesson.pdf", test_pdf(), True)["pages"][0]
        self.assertEqual(item["text"], "Sound speed")
        self.assertEqual(item["label"], "lesson.pdf · p.1")
        self.assertTrue(item["images"][0].startswith("data:image/jpeg;base64,"))

    @unittest.skipUnless(features()["figures"], "optional image support")
    def test_pptx_only_embedded_bitmaps(self):
        from PIL import Image
        img = io.BytesIO()
        Image.new("RGB", (64, 32), "teal").save(img, "PNG")
        raw = office({
            "ppt/presentation.xml": f'<p xmlns:r="{PR}"><sldId r:id="a"/></p>',
            "ppt/_rels/presentation.xml.rels": '<rels><r Id="a" Target="slides/slide1.xml"/></rels>',
            "ppt/slides/slide1.xml": f'<s xmlns:r="{PR}"><blip r:embed="img"/><blip r:embed="remote"/></s>',
            "ppt/slides/_rels/slide1.xml.rels":
                '<rels><r Id="img" Target="../media/pic.png"/>'
                '<r Id="remote" Target="https://example.com/pic.png" TargetMode="External"/></rels>',
            "ppt/media/pic.png": img.getvalue(),
        })
        result = read_document("test.pptx", raw, True)
        self.assertEqual(len(result["pages"][0]["images"]), 1)
        self.assertTrue(result["warnings"])


if __name__ == "__main__":
    unittest.main()
