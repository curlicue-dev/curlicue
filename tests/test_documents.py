"""Documents become text, and odd ones do no harm. The speeds of thinking turn into times."""
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import config
from harness import documents, effort, files, speeds
from harness.files import CommandError


def zipped(**parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
        for name, text in parts.items():
            file.writestr(name.replace("__", "/").replace("_xml", ".xml"), text)
    return out.getvalue()


W = '<w:document xmlns:w="w"><w:body>{}</w:body></w:document>'


class Documents(unittest.TestCase):
    def test_word(self):
        cell = "<w:tc><w:p><w:r><w:t>{}</w:t></w:r></w:p></w:tc>"
        body = "<w:p><w:r><w:t>High </w:t></w:r><w:r><w:t>tide</w:t></w:r></w:p><w:tbl><w:tr>" + cell.format("a") + cell.format("b") + "</w:tr></w:tbl>"
        self.assertEqual(documents.read("x.docx", zipped(word__document_xml=W.format(body))), "High tide\na | b")

    def test_excel(self):
        data = zipped(xl__workbook_xml='<w xmlns="s"><sheets><sheet name="Costs"/></sheets></w>', xl__sharedStrings_xml='<s xmlns="s"><si><t>Bread</t></si></s>',
                      xl__worksheets__sheet1_xml='<w xmlns="s"><row><c r="A1" t="s"><v>0</v></c><c r="C1"><v>2.5</v></c></row></w>')
        self.assertEqual(documents.read("x.xlsx", data), "## Sheet: Costs\nBread\t\t2.5")

    def test_slides_in_order(self):
        slide = '<p xmlns:a="a"><a:p><a:r><a:t>{}</a:t></a:r></a:p></p>'
        data = zipped(ppt__presentation_xml="<p/>", ppt__slides__slide10_xml=slide.format("last"), ppt__slides__slide2_xml=slide.format("first"))
        text = documents.read("x.pptx", data)
        self.assertLess(text.index("first"), text.index("last"))

    def test_other_kinds(self):
        page = b"<p>One</p><script>bad()</script><p>Two</p>"
        self.assertEqual(documents.read("a.html", page), page.decode())      # code to work on
        self.assertEqual(documents.read("a.html", page + b" " * documents.PAGE_CODE).split(), ["One", "Two"])      # saved to read
        self.assertEqual(documents.read("a.rtf", rb"{\rtf1{\fonttbl{\f0 Arial;}}Caf\'e9\par Two}"), "Caf\u00e9\nTwo")
        self.assertIn("Subject: Hi", documents.read("a.eml", b"Subject: Hi\nFrom: a@b.c\n\nHello"))
        self.assertIn("print(1)", documents.read("a.ipynb", b'{"cells": [{"cell_type": "code", "source": ["print(1)"]}]}'))
        self.assertEqual(documents.read("a.whatever", "na\u00efve".encode("utf-16")), "na\u00efve")
        self.assertIn("--- b.txt\nhello", documents.read("a.zip", zipped(**{"b.txt": "hello"})))

    def test_letters_of_other_countries(self):
        """FOUND: old Russian, Polish and Japanese files were read with western letters, and rich text from Word gave every such letter twice."""
        hello = "\u041f\u0440\u0438\u0432\u0435\u0442"
        for page, text in (("cp1251", hello), ("cp1250", "Za\u017c\u00f3\u0142\u0107"), ("cp932", "\u3053\u3093\u306b\u3061\u306f")):
            with mock.patch.object(documents, "usual", lambda: page), mock.patch.object(files, "usual", lambda: page):
                self.assertEqual(documents.read("a.txt", text.encode(page)), text)
                self.assertEqual(files.decode(text.encode(page)), (text, page))
            codes = "".join(f"\\'{b:02x}" for b in text.encode(page))
            self.assertEqual(documents.read("a.rtf", (r"{\rtf1\ansi\ansicpg%s{\fonttbl{\f0 Arial;}}%s\par Two}" % (page[2:], codes)).encode()), text + "\nTwo")
        word = "".join(f"\\u{ord(c)}\\'{c.encode('cp1251')[0]:02x}" for c in hello)
        self.assertEqual(documents.read("a.rtf", (r"{\rtf1\ansi\ansicpg1251\uc1 %s\par Two}" % word).encode()), hello + "\nTwo")

    def test_odd_files(self):
        entity = '<!DOCTYPE x [<!ENTITY a "aaaa">]>' + W.format("<w:p/>")
        with mock.patch.object(documents, "BIGGEST", 1000):
            self.refused("bomb.docx", zipped(word__document_xml=W.format("<w:p/>" * 5000)))
        for name, data in (("a.exe", b"MZ\0\0\1\2" * 50), ("a.docx", b"PK\x03\x04 broken"), ("a.docx", zipped(word__document_xml=entity)), ("a.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1old"), ("a.txt", b"  "), ("a.ipynb", b"[]")):
            self.refused(name, data)

    def refused(self, name, data):
        with self.assertRaises(CommandError):
            documents.read(name, data)


class Speeds(unittest.TestCase):
    def test_kept_and_shown(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "DATA_DIR", Path(folder)):
            key = next(k for k, m in config.MODELS.items() if m.can_think)
            model = config.MODELS[key]
            about = lambda: effort.choices(model)["levels"][-1]["about"]
            self.assertIn("tokens", about())
            self.assertNotIn("second", about())
            speeds.note(key, 40, measured=True)
            speeds.note(key, 20)
            self.assertEqual(speeds.thinking(key), 30)
            self.assertRegex(about(), r"about \d+ (seconds|minutes)")
            speeds.note("not linked", 9)
            for hidden in config.PRIVATE_MODELS:
                speeds.note(hidden, 9)
            self.assertEqual(list(speeds._all()), [key])


if __name__ == "__main__":
    unittest.main()
