import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from school import generate
from webapp import create_app, set_parent, ORIGIN

class WebTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        cfg = root/"profils.json"
        cfg.write_text('[{"name":"A","level":"CP"},{"name":"B","level":"CM1"}]')
        cfg.chmod(0o600)
        self.folder = generate(root/"library","a",level="CP").name
        set_parent(root,"parent1","a"*20,True)
        set_parent(root,"parent2","b"*20,False)
        self.ctx = patch.dict(os.environ, SCHOOL_FAMILY_DIR=str(root), SCHOOL_AUTH_DIR=str(root))
        self.ctx.start()
        self.addCleanup(self.ctx.stop)
        self.client = TestClient(create_app(),base_url=ORIGIN)
        self.auth = ("parent1","a"*20)
        self.headers = {"origin":ORIGIN,"x-school-request":"1"}

    def test_auth_and_pdf(self):
        self.assertEqual(self.client.get("/").status_code,401)
        self.assertEqual(self.client.get("/api/profiles",auth=self.auth).json()["profiles"],{"a":"CP","b":"CM1"})
        self.assertEqual(self.client.get(f"/api/pdf/a/{self.folder}/evaluation",auth=self.auth).status_code,200)
        self.assertEqual(self.client.get(f"/api/pdf/b/{self.folder}/evaluation",auth=self.auth).status_code,404)

    def test_generation_and_origin(self):
        self.assertEqual(self.client.post("/api/generate/b",auth=self.auth).status_code,403)
        self.assertEqual(self.client.post("/api/generate/b",auth=self.auth,headers=self.headers).status_code,200)
        self.assertEqual(self.client.post("/api/generate/unknown",auth=self.auth,headers=self.headers).status_code,404)

    def test_ai_permission_and_ocr(self):
        self.assertEqual(self.client.get("/api/models",auth=("parent2","b"*20)).status_code,403)
        self.assertEqual(self.client.post("/api/ask",auth=self.auth,headers=self.headers,json={"profile":"a","question":"test","model":"test","consent":False}).status_code,400)
        self.assertEqual(self.client.post("/api/ocr/a",auth=self.auth,headers=self.headers,content=b"not an image").status_code,400)
        with patch("webapp.subprocess.run") as run:
            run.return_value.stdout='[{"slug":"gpt-6-luna","display_name":"Luna"}]'
            self.assertEqual(self.client.get("/api/models",auth=self.auth).json()[0]["slug"],"gpt-6-luna")
            run.return_value.stdout="Réponse fictive"
            response=self.client.post("/api/ask",auth=self.auth,headers=self.headers,json={"profile":"a","question":"test","model":"gpt-6-luna","consent":True})
            self.assertEqual(response.json()["text"],"Réponse fictive")
            self.assertIn("CP",run.call_args.kwargs["input"])

    def test_assessment_api(self):
        import json
        from test_assessment import sample
        request = {"profile":"a","question":"Hébreu","model":"test","consent":True,"count":5}
        with patch("webapp.subprocess.run") as run:
            run.return_value.stdout="[OK] Réponse terminée\n"+json.dumps(sample())
            blocked=self.client.post("/api/assessment",auth=("parent2","b"*20),headers=self.headers,json=request)
            self.assertEqual(blocked.status_code,403)
            run.assert_not_called()
            result=self.client.post("/api/assessment",auth=self.auth,headers=self.headers,json=request)
            self.assertEqual(result.status_code,200)
            folder=result.json()["folder"]
            history=self.client.get("/api/library/a",auth=self.auth).json()
            self.assertEqual(history[0]["title"],sample()["title"])
            for kind in ("evaluation","corrige"):
                self.assertEqual(self.client.get(f"/api/pdf/a/{folder}/{kind}",auth=self.auth).status_code,200)
            run.return_value.stdout="invalide"
            self.assertEqual(self.client.post("/api/assessment",auth=self.auth,headers=self.headers,json=request).status_code,422)
            self.assertEqual(len(self.client.get("/api/library/a",auth=self.auth).json()),2)
