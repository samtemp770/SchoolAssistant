import sqlite3
import tempfile
import unittest
from pathlib import Path
from pypdf import PdfReader
from school import exercises, generate


class SchoolTest(unittest.TestCase):
    def test_questions(self):
        for seed in range(50):
            rows = exercises(seed)
            self.assertEqual(len(rows), 10)
            self.assertEqual(sum(r[0]=="présent" for r in rows), 5)
            self.assertEqual(len(set(rows)), 10)

    def test_private_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = generate(tmp, "A", 4)
            generate(tmp, "B", 8)
            blank, key = [PdfReader(folder/name).pages[0].extract_text() for name in ("evaluation.pdf","corrige.pdf")]
            for text, corrected in ((blank, False), (key, True)):
                expected = []
                for i, (tense, verb, subject, answer) in enumerate(exercises(4), 1):
                    if i in (1, 6):
                        expected.append(tense.capitalize())
                    expected.append(f"{i}.{subject}({verb})")
                    if corrected:
                        expected.append(answer)
                # Les versions de pypdf séparent différemment les blocs de texte.
                compact = "".join(text.split())
                self.assertEqual(compact[compact.index("Présent"):], "".join(expected))
            with sqlite3.connect(Path(tmp)/"library.sqlite3") as db:
                self.assertEqual(db.execute("SELECT folder FROM sheets WHERE profile='A'").fetchall(), [(folder.name,)])

    def test_no_data_in_repo(self):
        with self.assertRaises(ValueError):
            generate(Path(__file__).parent, "A")
