import sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chat"))
from ingest import MAX_WORDS, chunk_folder, docx_chunks, is_question, windows

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def paragraph(text, style=""):
    style_xml = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{style_xml}<w:r><w:t>{text}</w:t></w:r></w:p>"


class IngestTest(unittest.TestCase):
    def test_question_lines_are_recognised(self):
        self.assertTrue(is_question("● Yataqxana haqqı nə qədərdir?"))
        self.assertTrue(is_question("Sual 2: Təcrübə mümkündürmü?"))
        self.assertFalse(is_question("Aylıq ödəniş 75 manatdır."))

    def test_long_text_is_split_with_overlap(self):
        parts = windows([str(i) for i in range(MAX_WORDS + 50)])
        self.assertGreater(len(parts), 1)
        self.assertEqual(parts[1][0], parts[0][90])

    def test_each_question_becomes_a_chunk_with_its_heading(self):
        body = "".join([paragraph("Yataqxana"), paragraph("5. Ödəniş", "Heading2"),
                        paragraph("Yataqxana haqqı nə qədərdir?"), paragraph("Aylıq 75 manat."),
                        paragraph("Nə vaxt ödənilir?"), paragraph("Ayın sonunadək.")])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "yataqxana.docx"
            with zipfile.ZipFile(path, "w") as docx:
                docx.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
            chunks = docx_chunks(path)
        self.assertEqual([c["section"] for c in chunks],
                         ["5. Ödəniş — Yataqxana haqqı nə qədərdir?", "5. Ödəniş — Nə vaxt ödənilir?"])
        self.assertIn("Aylıq 75 manat.", chunks[0]["text"])
        self.assertEqual(chunks[0]["title"], "Yataqxana")

    def test_zip_of_the_dataset_is_read_like_its_folder(self):
        body = paragraph("Yataqxana") + paragraph("Yataqxana haqqı nə qədərdir?") + paragraph("Aylıq 75 manat.")
        with tempfile.TemporaryDirectory() as folder:
            docx = Path(folder) / "yataqxana.docx"
            with zipfile.ZipFile(docx, "w") as d:
                d.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
            archive = Path(folder) / "data.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.write(docx, "data/yataqxana.docx")
            self.assertEqual(chunk_folder(archive), chunk_folder(folder))


if __name__ == "__main__":
    unittest.main()
