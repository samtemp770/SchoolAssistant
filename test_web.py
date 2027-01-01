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
        self.headers = {"origin":ORIGIN,"x-school-request":"1"}
        self.assertEqual(self.client.post("/api/login",headers=self.headers,json={"username":"parent1","password":"a"*20}).status_code,200)
        self.second = TestClient(self.client.app,base_url=ORIGIN)
        self.assertEqual(self.second.post("/api/login",headers=self.headers,json={"username":"parent2","password":"b"*20}).status_code,200)

    def test_auth_and_pdf(self):
        self.assertEqual(TestClient(self.client.app,base_url=ORIGIN).get("/api/profiles").status_code,401)
        self.assertEqual(self.client.get("/api/profiles").json()["profiles"],{"a":"CP","b":"CM1"})
        self.assertEqual(self.client.get(f"/api/pdf/a/{self.folder}/evaluation").status_code,200)
        self.assertEqual(self.client.get(f"/api/pdf/b/{self.folder}/evaluation").status_code,404)

    def test_generation_and_origin(self):
        self.assertEqual(self.client.post("/api/generate/b").status_code,403)
        self.assertEqual(self.client.post("/api/generate/b",headers=self.headers).status_code,200)
        self.assertEqual(self.client.post("/api/generate/unknown",headers=self.headers).status_code,404)

    def test_ai_permission_and_ocr(self):
        self.assertEqual(self.second.get("/api/models").status_code,403)
        self.assertEqual(self.client.post("/api/ask",headers=self.headers,json={"profile":"a","question":"test","model":"test","consent":False}).status_code,400)
        self.assertEqual(self.client.post("/api/ocr/a",headers=self.headers,content=b"not an image").status_code,400)
        with patch("webapp.subprocess.run") as run:
            run.return_value.stdout='[{"slug":"gpt-6-luna","display_name":"Luna"}]'
            self.assertEqual(self.client.get("/api/models").json()[0]["slug"],"gpt-6-luna")
            run.return_value.stdout="Réponse fictive"
            response=self.client.post("/api/ask",headers=self.headers,json={"profile":"a","question":"test","model":"gpt-6-luna","consent":True})
            self.assertEqual(response.json()["text"],"Réponse fictive")
            self.assertIn("CP",run.call_args.kwargs["input"])

    def test_assessment_api(self):
        import json
        from test_assessment import sample
        request = {"profile":"a","question":"Hébreu","model":"test","consent":True,"count":5}
        with patch("webapp.subprocess.run") as run:
            run.return_value.stdout="[OK] Réponse terminée\n"+json.dumps(sample())
            blocked=self.second.post("/api/assessment",headers=self.headers,json=request)
            self.assertEqual(blocked.status_code,403)
            run.assert_not_called()
            result=self.client.post("/api/assessment",headers=self.headers,json=request)
            self.assertEqual(result.status_code,200)
            folder=result.json()["folder"]
            history=self.client.get("/api/library/a").json()
            self.assertEqual(history[0]["title"],sample()["title"])
            for kind in ("evaluation","corrige"):
                self.assertEqual(self.client.get(f"/api/pdf/a/{folder}/{kind}").status_code,200)
            run.return_value.stdout="invalide"
            self.assertEqual(self.client.post("/api/assessment",headers=self.headers,json=request).status_code,422)
            self.assertEqual(len(self.client.get("/api/library/a").json()),2)

    def test_pwa_session_and_logout(self):
        anonymous=TestClient(self.client.app,base_url=ORIGIN)
        self.assertIn("Votre espace familial",anonymous.get("/").text)
        self.assertEqual(anonymous.get("/manifest.webmanifest").json()["display"],"standalone")
        self.assertEqual(anonymous.get("/icon/192.png").headers["content-type"],"image/png")
        self.assertEqual(anonymous.post("/api/login",json={"username":"parent1","password":"a"*20}).status_code,403)
        self.assertEqual(anonymous.post("/api/login",headers=self.headers,json={"username":"parent1","password":"wrong"}).status_code,401)
        self.assertEqual(self.client.post("/api/logout",headers=self.headers).status_code,200)
        self.assertEqual(self.client.get("/api/profiles").status_code,401)
        self.assertEqual(self.second.get("/api/profiles").status_code,200)

    def test_body_limit_and_early_auth(self):
        anonymous=TestClient(self.client.app,base_url=ORIGIN)
        for path in ("/api/ask","/api/assessment"):
            self.assertEqual(anonymous.post(path,headers=self.headers,content=b"{"*70000).status_code,401)
            self.assertEqual(self.client.post(path,headers=self.headers,content=b"{"*70000).status_code,413)

    def test_https_origin(self):
        origin="https://school.example.ts.net"
        with patch.dict(os.environ,SCHOOL_HTTPS_ORIGIN=origin):
            client=TestClient(create_app(),base_url=origin)
            result=client.post("/api/login",headers={"origin":origin,"x-school-request":"1"},json={"username":"parent1","password":"a"*20})
            self.assertEqual(result.status_code,200)
            self.assertIn("Secure",result.headers["set-cookie"])
            self.assertIn("HttpOnly",result.headers["set-cookie"])
            self.assertEqual(result.headers["strict-transport-security"],"max-age=31536000")
            self.assertEqual(client.get("/api/profiles").status_code,200)
            self.assertEqual(client.post("/api/generate/a",headers=self.headers).status_code,403)
