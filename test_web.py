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

    def test_pdf_view_print_pages_and_permissions(self):
        from PIL import Image
        from io import BytesIO
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.lib.pagesizes import A4
        file=Path(self.temp.name)/"library"/self.folder/"evaluation.pdf"
        pdf=Canvas(str(file),pagesize=A4)
        for label in ("Page un","Page deux"):
            pdf.drawString(50,780,label)
            pdf.showPage()
        pdf.save()
        base=f"/api/pdf/a/{self.folder}/evaluation"
        anonymous=TestClient(self.client.app,base_url=ORIGIN)
        for suffix in ("","/view","/page/1"):
            self.assertEqual(anonymous.get(base+suffix).status_code,401)
            self.assertEqual(self.client.get(base.replace("/a/","/b/")+suffix).status_code,404)
        view=self.client.get(base+"/view")
        self.assertEqual(view.status_code,200)
        self.assertIn('id="printpdf"',view.text)
        self.assertIn(base+"/page/1",view.text)
        self.assertIn(base+"/page/2",view.text)
        self.assertIn("no-store",view.headers["cache-control"])
        self.assertIn("attachment",self.client.get(base).headers["content-disposition"])
        self.assertIn("inline",self.client.get(base+"?inline=true").headers["content-disposition"])
        self.assertEqual(self.client.get(base+"/page/3").status_code,404)
        self.assertEqual(self.client.get(base+"/page/0").status_code,404)
        for n in (1,2):
            response=self.second.get(base+f"/page/{n}")
            self.assertEqual(response.status_code,200,response.text[:150])
            self.assertEqual(response.headers["content-type"],"image/png")
            self.assertEqual(response.headers["cache-control"],"no-store")
            with Image.open(BytesIO(response.content)) as img:
                self.assertEqual(img.height,2600)
                self.assertGreater(img.width,1800)
        self.assertEqual(self.client.get("/assets/pdf-view.js").status_code,200)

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

    def test_manual_homework_agenda(self):
        item={"due":"2027-01-08","subject":"Français","kind":"evaluation","details":"Relire la leçon. שלום"}
        anonymous=TestClient(self.client.app,base_url=ORIGIN)
        self.assertEqual(anonymous.get("/api/agenda/a").status_code,401)
        self.assertEqual(anonymous.post("/api/agenda/a",headers=self.headers,json=item).status_code,401)
        self.assertEqual(self.client.post("/api/agenda/a",json=item).status_code,403)
        self.assertEqual(self.client.post("/api/agenda/unknown",headers=self.headers,json=item).status_code,404)
        self.assertEqual(self.client.post("/api/agenda/a",headers=self.headers,json={**item,"details":" "}).status_code,400)
        self.assertEqual(self.client.post("/api/agenda/a",headers=self.headers,json={**item,"due":"2027-02-31"}).status_code,422)
        self.assertEqual(self.client.post("/api/agenda/a",headers=self.headers,content=b"{"*70000).status_code,413)
        response=self.client.post("/api/agenda/a",headers=self.headers,json=item)
        self.assertEqual(response.status_code,201,response.text)
        ident=response.json()["id"]
        self.assertEqual(self.client.post("/api/agenda/a",headers=self.headers,json=item).status_code,409)
        self.assertEqual(self.second.get("/api/agenda/a").json()[0]["details"],item["details"])
        self.assertEqual(self.client.get("/api/agenda/b").json(),[])
        path=f"/api/agenda/a/{ident}"
        self.assertEqual(self.client.post(f"/api/agenda/b/{ident}/status",headers=self.headers,json={"done":True}).status_code,404)
        self.assertEqual(self.second.post(path+"/status",headers=self.headers,json={"done":True}).status_code,200)
        # Re-open the app to verify that homework persists independently of sessions.
        other=TestClient(create_app(),base_url=ORIGIN)
        other.post("/api/login",headers=self.headers,json={"username":"parent1","password":"a"*20})
        self.assertEqual(other.get("/api/agenda/a").json()[0]["done"],1)
        self.assertEqual((Path(self.temp.name)/"agenda.sqlite3").stat().st_mode & 0o777,0o600)
        self.assertEqual(self.client.delete(f"/api/agenda/b/{ident}",headers=self.headers).status_code,404)
        self.assertEqual(self.client.delete(path).status_code,403)
        self.assertEqual(self.client.delete(path,headers=self.headers).status_code,200)
        self.assertEqual(self.second.get("/api/agenda/a").json(),[])

    def test_captures_private_and_cascade(self):
        import base64,sqlite3
        from io import BytesIO
        from PIL import Image
        stream=BytesIO();Image.new("RGB",(200,100),"white").save(stream,format="PNG")
        encoded=base64.b64encode(stream.getvalue()).decode()
        item={"due":"2027-01-08","subject":"Français","kind":"devoir","details":"","screenshots":[encoded,encoded]}
        headers={**self.headers,"x-school-captures":"1"}
        response=self.client.post("/api/agenda/a",headers=headers,json=item)
        self.assertEqual(response.status_code,201,response.text)
        ident=response.json()["id"]
        row=self.client.get("/api/agenda/a").json()[0]
        self.assertEqual(row["captures"],2)
        self.assertNotIn("screenshots",row)
        url=f"/api/agenda/a/{ident}/capture/1"
        self.assertEqual(TestClient(self.client.app,base_url=ORIGIN).get(url).status_code,401)
        self.assertEqual(self.second.get(url).headers["content-type"],"image/jpeg")
        self.assertEqual(self.client.get(url.replace("/a/","/b/")).status_code,404)
        self.assertEqual(self.client.post("/api/agenda/a",headers=headers,json={**item,"screenshots":["bad"]}).status_code,400)
        self.assertEqual(self.client.delete(f"/api/agenda/a/{ident}",headers=self.headers).status_code,200)
        self.assertEqual(self.client.get(url).status_code,404)
        with sqlite3.connect(Path(self.temp.name)/"agenda.sqlite3") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM homework_images").fetchone()[0],0)

    def test_source_and_revision(self):
        import json,zipfile
        from io import BytesIO
        from reportlab.pdfgen.canvas import Canvas
        source="/api/source/a?lang=eng"
        anonymous=TestClient(self.client.app,base_url=ORIGIN)
        self.assertEqual(anonymous.post(source,headers=self.headers,content=b"hello").status_code,401)
        response=self.second.post(source,headers={**self.headers,"content-type":"text/plain"},content=b"Text for revision")
        self.assertEqual(response.json()["text"],"Text for revision")
        stream=BytesIO();pdf=Canvas(stream);pdf.drawString(55,700,"The verb to be");pdf.save()
        response=self.client.post(source,headers=self.headers,content=stream.getvalue())
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn("The verb to be",response.json()["text"])
        stream=BytesIO()
        with zipfile.ZipFile(stream,"w") as archive:
            archive.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Word lesson</w:t></w:r></w:p></w:body></w:document>')
        self.assertEqual(self.client.post(source,headers=self.headers,content=stream.getvalue()).json()["text"],"Word lesson")
        self.assertEqual(self.client.post(source,headers=self.headers,content=b"invalid").status_code,422)
        from PIL import Image,ImageDraw,ImageFont
        image=Image.new("RGB",(900,200),"white")
        ImageDraw.Draw(image).text((40,60),"REVISION LESSON",font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",48),fill="black")
        stream=BytesIO();image.save(stream,format="PNG")
        response=self.client.post(source,headers=self.headers,content=stream.getvalue())
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn("REVISION LESSON",response.json()["text"])
        stream=BytesIO();image.save(stream,format="PDF")
        response=self.client.post(source,headers=self.headers,content=stream.getvalue())
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn("REVISION LESSON",response.json()["text"])
        data={"profile":"a","question":"PDF fiche de révision","source":"The verb to be","model":"test","consent":True}
        revision={"title":"Fiche de français","sections":[{"heading":"Règle","text":"Être au présent."},{"heading":"Exemple","text":"Je suis. שלום"}]}
        with patch("webapp.subprocess.run") as run:
            run.return_value.stdout=json.dumps(revision)
            self.assertEqual(self.second.post("/api/revision",headers=self.headers,json=data).status_code,403)
            self.assertEqual(self.client.post("/api/revision",headers=self.headers,json={**data,"consent":False}).status_code,400)
            run.assert_not_called()
            result=self.client.post("/api/revision",headers=self.headers,json=data)
            self.assertEqual(result.status_code,200,result.text)
            self.assertIn("The verb to be",run.call_args.kwargs["input"])
            folder=result.json()["folder"]
            history=self.client.get("/api/library/a").json()
            self.assertEqual(history[0]["kind"],"revision")
            self.assertEqual(self.client.get(f"/api/pdf/a/{folder}/revision/view").status_code,200)
            self.assertEqual(self.client.get(f"/api/pdf/a/{folder}/revision").status_code,200)
            self.assertEqual(self.client.get(f"/api/pdf/a/{folder}/corrige").status_code,404)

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
