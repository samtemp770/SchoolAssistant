"""Cryptographic WebAuthn tests using a synthetic P-256 authenticator."""
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from passkeys import Passkeys,b64
from webapp import create_app,set_parent

AVAILABLE=importlib.util.find_spec("webauthn") is not None
ORIGIN="https://school.example.ts.net"
RP="school.example.ts.net"
HEADERS={"origin":ORIGIN,"x-school-request":"1"}

@unittest.skipUnless(AVAILABLE,"Installer la dépendance WebAuthn pour les tests cryptographiques")
class PasskeyTest(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives.asymmetric import ec
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.key=ec.generate_private_key(ec.SECP256R1())
        self.cid=os.urandom(32)
        self.keys=Passkeys(self.root/"passkeys.sqlite3",RP,ORIGIN)

    def data(self,kind,challenge,origin=ORIGIN):
        return json.dumps({"type":"webauthn."+kind,"challenge":challenge,"origin":origin,"crossOrigin":False}).encode()

    def register_credential(self,options,origin=ORIGIN):
        import cbor2
        n=self.key.public_key().public_numbers()
        cose=cbor2.dumps({1:2,3:-7,-1:1,-2:n.x.to_bytes(32,"big"),-3:n.y.to_bytes(32,"big")})
        auth=hashlib.sha256(RP.encode()).digest()+bytes([0x45])+bytes(4)+bytes(16)+len(self.cid).to_bytes(2,"big")+self.cid+cose
        att=cbor2.dumps({"fmt":"none","attStmt":{},"authData":auth})
        return {"id":b64(self.cid),"rawId":b64(self.cid),"type":"public-key","clientExtensionResults":{},"response":{"clientDataJSON":b64(self.data("create",options["challenge"],origin)),"attestationObject":b64(att),"transports":["internal"]}}

    def assertion(self,options,counter=1,flags=0x05,origin=ORIGIN):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        client=self.data("get",options["challenge"],origin)
        auth=hashlib.sha256(RP.encode()).digest()+bytes([flags])+counter.to_bytes(4,"big")
        signature=self.key.sign(auth+hashlib.sha256(client).digest(),ec.ECDSA(hashes.SHA256()))
        return {"id":b64(self.cid),"rawId":b64(self.cid),"type":"public-key","clientExtensionResults":{},"response":{"clientDataJSON":b64(client),"authenticatorData":b64(auth),"signature":b64(signature),"userHandle":None}}

    def test_verification_replay_and_user_binding(self):
        reg=self.keys.begin_registration("parent1","session1")
        with self.assertRaises(Exception):
            self.keys.finish_registration("parent2","session2",reg["flow"],self.register_credential(reg["options"]))
        reg=self.keys.begin_registration("parent1","session1")
        self.keys.finish_registration("parent1","session1",reg["flow"],self.register_credential(reg["options"]))
        self.assertEqual(self.keys.state(["parent1"])["parent1"],{"registered":True,"tested":False})
        auth=self.keys.begin_authentication("parent1","browser")
        response=self.assertion(auth["options"])
        self.assertEqual(self.keys.finish_authentication(auth["flow"],response,"browser"),"parent1")
        self.assertTrue(self.keys.state(["parent1"])["parent1"]["tested"])
        with self.assertRaises(Exception):
            self.keys.finish_authentication(auth["flow"],response,"browser")
        auth=self.keys.begin_authentication("parent2","browser")
        with self.assertRaises(Exception):
            self.keys.finish_authentication(auth["flow"],self.assertion(auth["options"],2),"browser")

    def test_origin_and_user_verification(self):
        reg=self.keys.begin_registration("parent1","session")
        with self.assertRaises(Exception):
            self.keys.finish_registration("parent1","session",reg["flow"],self.register_credential(reg["options"],"https://wrong.example"))
        reg=self.keys.begin_registration("parent1","session")
        self.keys.finish_registration("parent1","session",reg["flow"],self.register_credential(reg["options"]))
        auth=self.keys.begin_authentication("parent1","browser")
        with self.assertRaises(Exception):
            self.keys.finish_authentication(auth["flow"],self.assertion(auth["options"],flags=1),"browser")
        self.assertFalse(self.keys.state(["parent1"])["parent1"]["tested"])

    def test_web_enrollment_and_password_disable(self):
        cfg=self.root/"profils.json"
        cfg.write_text('[{"name":"A","level":"CP"}]')
        cfg.chmod(0o600)
        set_parent(self.root,"parent1","a"*20,True)
        env={"SCHOOL_FAMILY_DIR":str(self.root),"SCHOOL_AUTH_DIR":str(self.root),"SCHOOL_HTTPS_ORIGIN":ORIGIN,"SCHOOL_PASSKEY_MODE":"setup"}
        with patch.dict(os.environ,env):
            app=create_app()
            client=TestClient(app,base_url=ORIGIN)
            self.assertEqual(client.post("/api/login",headers=HEADERS,json={"username":"parent1","password":"a"*20}).status_code,200)
            reg=client.post("/api/passkeys/register/start",headers=HEADERS,json={}).json()
            finish=client.post("/api/passkeys/register/finish",headers=HEADERS,json={"flow":reg["flow"],"credential":self.register_credential(reg["options"])})
            self.assertEqual(finish.status_code,200,finish.text)
            client.post("/api/logout",headers=HEADERS)
            start=client.post("/api/passkeys/login/start",headers=HEADERS,json={"username":"parent1"}).json()
            finish=client.post("/api/passkeys/login/finish",headers=HEADERS,json={"flow":start["flow"],"credential":self.assertion(start["options"])})
            self.assertEqual(finish.status_code,200,finish.text)
            self.assertEqual(client.get("/api/profiles").status_code,200)
        with patch.dict(os.environ,{**env,"SCHOOL_PASSKEY_MODE":"only"}):
            client=TestClient(create_app(),base_url=ORIGIN)
            self.assertEqual(client.post("/api/login",headers=HEADERS,json={"username":"parent1","password":"a"*20}).status_code,403)
            start=client.post("/api/passkeys/login/start",headers=HEADERS,json={"username":"parent1"}).json()
            finish=client.post("/api/passkeys/login/finish",headers=HEADERS,json={"flow":start["flow"],"credential":self.assertion(start["options"],2)})
            self.assertEqual(finish.status_code,200,finish.text)
            self.assertEqual(client.get("/api/profiles").status_code,200)
            self.assertEqual(client.post("/api/passkeys/register/start",headers=HEADERS,json={}).status_code,403)
