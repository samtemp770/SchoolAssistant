import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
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
            with closing(sqlite3.connect(Path(tmp)/"library.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT folder FROM sheets WHERE profile='A'").fetchall(), [(folder.name,)])

    def test_no_data_in_repo(self):
        with self.assertRaises(ValueError):
            generate(Path(__file__).parent, "A")

    def test_cp(self):
        from school import additions
        for seed in range(100):
            rows = additions(seed)
            self.assertEqual(len(set(rows)), 10)
            self.assertTrue(all(0 < a <= b and a+b <= 10 for a,b in rows))
        with tempfile.TemporaryDirectory() as tmp:
            folder = generate(tmp, "A", 4, level="CP")
            for name in ("evaluation", "corrige"):
                pages = PdfReader(folder/(name+".pdf")).pages
                self.assertEqual(len(pages), 1)
                text = "".join(pages[0].extract_text().split())
                expected = "".join(f"{n}.{a}+{b}=" + (str(a+b) if name=="corrige" else "")
                                   for n,(a,b) in enumerate(additions(4),1))
                self.assertTrue(text.endswith(expected))

    def test_profiles(self):
        from profiles import profiles, worksheet
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp)/"example.json"
            cfg.write_text('[{"name":"A","level":"CP"},{"name":"B","level":"CM1"}]')
            cfg.chmod(0o600)
            for name, prefix in [("a","cp-"),("B","cm1-")]:
                self.assertTrue(worksheet(cfg,name,tmp).name.startswith(prefix))
            with self.assertRaises(ValueError):
                worksheet(cfg,"C",tmp)
            cfg.chmod(0o644)
            with self.assertRaises(PermissionError):
                profiles(cfg)
            cfg.chmod(0o600)
            cfg.write_text('[{"name":"A","level":"CP"},{"name":"a","level":"CM1"}]')
            with self.assertRaises(ValueError):
                profiles(cfg)
