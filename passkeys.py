"""Server-side WebAuthn ceremonies using py_webauthn. No private keys are stored."""
import base64
import hashlib
import json
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path


def b64(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


class Passkeys:
    def __init__(self, path, rp_id, origin):
        import webauthn
        from webauthn.helpers import structs
        self.api = webauthn
        self.structs = structs
        self.path = Path(path)
        self.rp_id, self.origin = rp_id, origin
        self.pending = {}
        self.lock = threading.RLock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            row = db.execute("SELECT value FROM settings WHERE key='origin'").fetchone()
            if row and row[0] != origin:
                raise ValueError("Origine WebAuthn modifiée")
            db.execute("INSERT OR IGNORE INTO settings VALUES ('origin',?)",(origin,))
            db.execute("CREATE TABLE IF NOT EXISTS handles (user TEXT PRIMARY KEY, handle BLOB UNIQUE NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS credentials (
                id BLOB PRIMARY KEY, user TEXT NOT NULL, public_key BLOB NOT NULL,
                count INTEGER NOT NULL, tested INTEGER NOT NULL DEFAULT 0)""")
        self.path.chmod(0o600)

    def state(self, users):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            return {user: {"registered": bool(count), "tested": bool(tested)} for user in users
                for count, tested in [db.execute(
                    "SELECT COUNT(*),COALESCE(MAX(tested),0) FROM credentials WHERE user=?",(user,)
                ).fetchone()]}

    def remember(self, kind, user, challenge, binding):
        now = time.monotonic()
        self.pending = {k:v for k,v in self.pending.items() if v[4] > now}
        if len(self.pending) >= 64:
            raise ValueError("Trop de demandes en cours")
        flow = secrets.token_urlsafe(32)
        self.pending[flow] = (kind,user,challenge,binding,now+180)
        return flow

    def consume(self, flow, kind, user=None, binding=None):
        data = self.pending.pop(flow,None)
        if not data or data[0] != kind or data[4] <= time.monotonic():
            raise ValueError("Demande expirée")
        if user is not None and (data[1] != user or data[3] != binding):
            raise ValueError("Demande non autorisée")
        return data

    def begin_registration(self, user, binding):
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            row = db.execute("SELECT handle FROM handles WHERE user=?",(user,)).fetchone()
            handle = row[0] if row else secrets.token_bytes(32)
            if not row:
                db.execute("INSERT INTO handles VALUES (?,?)",(user,handle))
            ids = db.execute("SELECT id FROM credentials WHERE user=?",(user,)).fetchall()
            if len(ids) >= 5:
                raise ValueError("Nombre maximal de passkeys atteint")
            options = self.api.generate_registration_options(
                rp_id=self.rp_id, rp_name="SchoolAssistant", user_name=user,
                user_display_name=user, user_id=handle, timeout=120000,
                attestation=self.structs.AttestationConveyancePreference.NONE,
                authenticator_selection=self.structs.AuthenticatorSelectionCriteria(
                    resident_key=self.structs.ResidentKeyRequirement.REQUIRED,
                    user_verification=self.structs.UserVerificationRequirement.REQUIRED,
                ),
                exclude_credentials=[self.structs.PublicKeyCredentialDescriptor(id=r[0]) for r in ids])
            flow = self.remember("register",user,options.challenge,binding)
        return {"flow":flow,"options":json.loads(self.api.options_to_json(options))}

    def finish_registration(self, user, binding, flow, credential):
        with self.lock:
            data = self.consume(flow,"register",user,binding)
            verified = self.api.verify_registration_response(
                credential=credential,expected_challenge=data[2],expected_origin=self.origin,
                expected_rp_id=self.rp_id,require_user_verification=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                if db.execute("SELECT COUNT(*) FROM credentials WHERE user=?",(user,)).fetchone()[0] >= 5:
                    raise ValueError("Nombre maximal de passkeys atteint")
                db.execute("INSERT INTO credentials (id,user,public_key,count) VALUES (?,?,?,?)",
                    (verified.credential_id,user,verified.credential_public_key,verified.sign_count))

    def begin_authentication(self, user, binding):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            ids = db.execute("SELECT id FROM credentials WHERE user=?",(user,)).fetchall()
            # A dummy credential avoids disclosing whether a username was enrolled.
            if not ids:
                ids = [(secrets.token_bytes(32),)]
            options = self.api.generate_authentication_options(
                rp_id=self.rp_id,timeout=120000,user_verification=self.structs.UserVerificationRequirement.REQUIRED,
                allow_credentials=[self.structs.PublicKeyCredentialDescriptor(id=r[0]) for r in ids])
            flow = self.remember("login",user,options.challenge,binding)
        return {"flow":flow,"options":json.loads(self.api.options_to_json(options))}

    def finish_authentication(self, flow, credential, binding):
        with self.lock:
            data = self.consume(flow,"login")
            if data[3] != binding:
                raise ValueError("Demande non autorisée")
            user = data[1]
            cred_id = self.api.base64url_to_bytes(credential["id"])
            with closing(sqlite3.connect(self.path)) as db, db:
                row = db.execute("""SELECT c.public_key,c.count,h.handle FROM credentials c
                    JOIN handles h ON c.user=h.user WHERE c.id=? AND c.user=?""",(cred_id,user)).fetchone()
                if not row:
                    raise ValueError("Passkey inconnue")
                if credential["response"].get("userHandle") is not None:
                    if self.api.base64url_to_bytes(credential["response"]["userHandle"]) != row[2]:
                        raise ValueError("Utilisateur incorrect")
                verified = self.api.verify_authentication_response(
                    credential=credential,expected_challenge=data[2],expected_origin=self.origin,
                    expected_rp_id=self.rp_id,credential_public_key=row[0],
                    credential_current_sign_count=row[1],require_user_verification=True)
                if verified.credential_id != cred_id:
                    raise ValueError("Identifiant incorrect")
                db.execute("UPDATE credentials SET count=?,tested=1 WHERE id=?",
                    (verified.new_sign_count,cred_id))
            return user
