import json
import tempfile
import unittest
from pathlib import Path
from pypdf import PdfReader
from school import generate
from assessment import parse_assessment, save_assessment

def sample():
    return {"title":"Révision - français et hébreu", "questions":[{"question":f"Question {i} : traduis שלום","answer":f"Réponse secrète {i} : bonjour","lines":2} for i in range(5)]}

class AssessmentTest(unittest.TestCase):
    def test_strict_data(self):
        data = sample()
        parsed = parse_assessment("[OK] Modèle test\n[OK] Réponse terminée\n"+json.dumps(data),5)
        self.assertEqual(parsed,data)
        data["questions"][1]["question"]=data["questions"][0]["question"]
        with self.assertRaises(ValueError):
            parse_assessment(json.dumps(data),5)
        with self.assertRaises(ValueError):
            parse_assessment("texte libre",5)

    def test_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            generate(root,"a",level="CP")
            folder=save_assessment(root,"a","CP",sample(),"test")
            subject=PdfReader(folder/"evaluation.pdf")
            key=PdfReader(folder/"corrige.pdf")
            self.assertTrue(len(subject.pages)>=1)
            self.assertNotIn("secrète","".join(p.extract_text() for p in subject.pages))
            self.assertIn("Réponse secrète","".join(p.extract_text() for p in key.pages))
            self.assertTrue(any(len(p.images)>0 for p in subject.pages))
            self.assertTrue(all(not f.stat().st_mode&0o077 for f in folder.iterdir()))
