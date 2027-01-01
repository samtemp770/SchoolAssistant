"""Bounded local extraction; files are temporary, never sent to an AI."""
import base64
import binascii
import io
import os
import re
import subprocess
import tempfile
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageOps

FILE_LIMIT=8*1024*1024
SOURCE_LIMIT=12000
CAPTURE_LIMIT=5*1024*1024
LANGS=("fra","heb","fra+heb","eng")


def clean_image(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.format not in ("JPEG","PNG","WEBP") or image.width*image.height>24000000:
            raise ValueError("Image non valide")
        image=ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((3600,3600))
        return image


def normalize_capture(encoded):
    if len(encoded)>((CAPTURE_LIMIT+2)//3)*4:
        raise ValueError("Capture trop volumineuse (5 Mo maximum)")
    raw=base64.b64decode(encoded,validate=True)
    if len(raw)>CAPTURE_LIMIT:
        raise ValueError("Capture trop volumineuse")
    image=clean_image(raw)
    output=io.BytesIO()
    image.save(output,format="JPEG",quality=92,optimize=True)
    if len(output.getvalue())>CAPTURE_LIMIT:
        raise ValueError("Capture trop volumineuse après conversion")
    return output.getvalue()


def extract_document(data,lang,mime):
    if not data or len(data)>FILE_LIMIT or lang not in LANGS:
        raise ValueError("Document ou langue non valide")
    deadline=time.monotonic()+80
    def run(args):
        remaining=deadline-time.monotonic()
        if remaining<=0:raise ValueError("Lecture trop longue. Divisez le document.")
        # Linux resource limits apply only to the local parser process.
        result=subprocess.run(["prlimit","--as=805306368","--cpu=30","--fsize=33554432","--",*args],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=min(remaining,25),
            check=True,env={**os.environ,"LC_ALL":"C"})
        if len(result.stdout)>16*1024*1024:
            raise ValueError("Document trop volumineux")
        return result.stdout
    def image_text(path):
        return run(["tesseract",str(path),"stdout","-l",lang]).decode("utf-8",errors="replace")
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if data.startswith(b"%PDF-"):
            path=folder/"source.pdf";path.write_bytes(data)
            info=run(["pdfinfo",str(path)]).decode("utf-8",errors="replace")
            match=re.search(r"^Pages:\s*(\d+)\s*$",info,re.M)
            if not match or not 1<=int(match.group(1))<=12:
                raise ValueError("PDF de 12 pages maximum. Divisez le fichier.")
            pages=int(match.group(1))
            content=run(["pdftotext","-layout","-f","1","-l",str(pages),str(path),"-"]).decode("utf-8",errors="replace").split("\f")
            content=(content+[""]*pages)[:pages]
            blank=[i for i,t in enumerate(content) if len(t.strip())<10]
            if len(blank)>6:raise ValueError("PDF numérisé : 6 pages à lire par fichier au maximum.")
            for i in blank:
                n=str(i+1); image=folder/"page.png"
                image.write_bytes(run(["pdftoppm","-f",n,"-l",n,"-scale-to","2400","-singlefile","-png",str(path)]))
                content[i]=image_text(image)
            text="\n\n".join(f"Page {i+1}\n{t.strip()}" for i,t in enumerate(content) if t.strip())
            kind="PDF"
        elif data.startswith(b"PK\x03\x04"):
            with zipfile.ZipFile(io.BytesIO(data)) as doc:
                entry=doc.getinfo("word/document.xml")
                if entry.file_size>2*1024*1024:raise ValueError("Document Word trop long")
                xml=doc.read(entry)
                if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                    raise ValueError("XML non autorisé")
                tree=ET.fromstring(xml)
                ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                text="\n".join("".join(n.text or "" for n in p.findall(".//w:t",ns)) for p in tree.findall(".//w:p",ns))
            kind="Word"
        elif mime=="text/plain":
            text=data.decode("utf-8-sig")
            kind="Texte"
        else:
            image=clean_image(data)
            path=folder/"source.png";image.save(path)
            text=image_text(path)
            kind="Image"
    text="".join(c for c in text if c in "\n\t" or ord(c)>=32).strip()
    if not text:
        raise ValueError("Aucun texte lisible. Vérifiez le document ou la langue.")
    return {"text":text[:SOURCE_LIMIT],"truncated":len(text)>SOURCE_LIMIT,"format":kind}
