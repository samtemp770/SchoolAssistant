"""Validate generated assessment data and create separate printable PDFs."""
import json
import os
import re
import shutil
import sqlite3
import tempfile
import unicodedata
from contextlib import closing
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def clean_text(value, size):
    if not isinstance(value, str) or not value.strip() or len(value) > size:
        raise ValueError("Texte invalide")
    if any(unicodedata.category(c) in ("Cc", "Cf", "Cs") and c not in "\n\t" for c in value):
        raise ValueError("Caractères non autorisés")
    return " ".join(value.split())


def parse_assessment(stdout, count):
    if count not in (5, 10):
        raise ValueError("Nombre de questions invalide")
    if "[OK] Réponse terminée\n" in stdout:
        stdout = stdout.split("[OK] Réponse terminée\n", 1)[1]
    raw = stdout.strip()
    if len(raw) > 25000:
        raise ValueError("Réponse trop longue")
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", raw, re.S)
    data = json.loads(fence.group(1) if fence else raw)
    if not isinstance(data, dict) or set(data) != {"title", "questions"}:
        raise ValueError("Structure invalide")
    rows = data["questions"]
    if not isinstance(rows, list) or len(rows) != count:
        raise ValueError("Nombre de questions incorrect")
    result = {"title": clean_text(data["title"], 120), "questions": []}
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"question", "answer", "lines"}:
            raise ValueError("Question invalide")
        q = clean_text(row["question"], 350)
        answer = clean_text(row["answer"], 400)
        lines = row["lines"]
        if q.casefold() in seen or type(lines) is not int or lines not in (1, 2, 3, 4):
            raise ValueError("Doublon ou espace invalide")
        seen.add(q.casefold())
        result["questions"].append({"question": q, "answer": answer, "lines": lines})
    return result


def direction(text):
    for char in text:
        bidi = unicodedata.bidirectional(char)
        if bidi in ("R", "AL"):
            return "rtl"
        if bidi == "L":
            return "ltr"
    return "ltr"


def hebrew(text):
    return any("\u0590" <= c <= "\u05ff" for c in text)


def lines_for(text, font_path, size, width):
    font = ImageFont.truetype(font_path, size * 3)
    def fits(value):
        return font.getlength(value, direction=direction(value)) <= width * 3
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if fits(trial):
            line = trial
            continue
        if line:
            lines.append(line)
            line = ""
        for char in word:
            if line and not fits(line+char):
                lines.append(line)
                line = ""
            line += char
    if line:
        lines.append(line)
    return lines


def draw_line(pdf, text, x, y, width, size, font_path):
    if not hebrew(text):
        pdf.setFont("SchoolUnicode", size)
        pdf.drawString(x, y, text)
        return
    font = ImageFont.truetype(font_path, size * 3)
    way = direction(text)
    box = font.getbbox(text, direction=way)
    w, h = box[2]-box[0]+8, box[3]-box[1]+8
    img = Image.new("RGB", (max(8,w), max(8,h)), "white")
    ImageDraw.Draw(img).text((4-box[0],4-box[1]), text, font=font, fill=(28,44,40), direction=way)
    left = x + width - w/3 if way == "rtl" else x
    pdf.drawImage(ImageReader(img), left, y-2, w/3, h/3)


def render(path, data, grade, key, font_path):
    if not features.check("raqm"):
        raise ValueError("Support du texte bidirectionnel absent")
    pdfmetrics.registerFont(TTFont("SchoolUnicode", font_path))
    pdf = Canvas(str(path), pagesize=A4)
    pdf.setTitle(("Corrigé" if key else "Évaluation") + " | " + data["title"])
    width = 497
    size = 16 if grade == "CP" else 13
    step = size + 8
    points = 20 // len(data["questions"])
    page = 0

    def start():
        nonlocal page
        if page:
            pdf.showPage()
        page += 1
        pdf.setFillColorRGB(.12,.23,.20)
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(49, 789, ("CORRIGÉ" if key else "ÉVALUATION") + "  /  " + grade)
        pdf.drawRightString(546, 789, "Barème : 20 points")
        pdf.setFont("Helvetica", 10)
        pdf.drawRightString(546, 32, str(page))
        y = 751
        for line in lines_for(data["title"], font_path, 20, width):
            draw_line(pdf, line, 49, y, width, 20, font_path)
            y -= 28
        if not key and page == 1:
            pdf.setFont("Helvetica", 12)
            pdf.drawString(49, y-10, "Prénom : __________________       Date : ______________")
            y -= 40
        return y-18

    y = top = start()
    for number, row in enumerate(data["questions"], 1):
        q = lines_for(row["question"], font_path, size, width)
        a = lines_for(row["answer"], font_path, size, width) if key else []
        need = step*(len(q)+len(a)+1+(0 if key else row["lines"]))+18
        if y-need < 60 and y != top:
            y = top = start()
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(49,y,f"{number}.")
        pdf.drawRightString(546,y,f"{points} pts")
        y-=step
        for line in q+a:
            if y < 62:
                y = top = start()
            draw_line(pdf,line,49,y,width,size,font_path)
            y-=step
        if not key:
            if y-step*row["lines"] < 60:
                y = top = start()
            pdf.setStrokeColorRGB(.65,.71,.67)
            for _ in range(row["lines"]):
                pdf.line(49,y-4,546,y-4)
                y-=step
        y-=18
    pdf.save()


def save_assessment(root, profile, grade, data, model, font_path=FONT):
    root = Path(root).resolve(strict=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise PermissionError("Stockage privé requis")
    if grade not in ("CP","CM1"):
        raise ValueError("Niveau invalide")
    folder = Path(tempfile.mkdtemp(prefix="ai-"+grade.lower()+"-", dir=root))
    try:
        render(folder/"evaluation.pdf",data,grade,False,font_path)
        render(folder/"corrige.pdf",data,grade,True,font_path)
        (folder/"metadata.json").write_text(json.dumps({"title":data["title"],"model":model},ensure_ascii=False))
        for file in folder.iterdir():
            file.chmod(0o600)
        with closing(sqlite3.connect(root/"library.sqlite3")) as db, db:
            db.execute("INSERT INTO sheets(profile,folder) VALUES (?,?)",(profile,folder.name))
        return folder
    except Exception:
        shutil.rmtree(folder)
        raise


def parse_revision(stdout):
    if "[OK] Réponse terminée\n" in stdout:
        stdout=stdout.split("[OK] Réponse terminée\n",1)[1]
    raw=stdout.strip()
    if len(raw)>25000:
        raise ValueError("Réponse trop longue")
    fence=re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```",raw,re.S)
    data=json.loads(fence.group(1) if fence else raw)
    if not isinstance(data,dict) or set(data)!={"title","sections"}:
        raise ValueError("Structure invalide")
    sections=data["sections"]
    if not isinstance(sections,list) or not 2<=len(sections)<=8:
        raise ValueError("Sections invalides")
    result={"title":clean_text(data["title"],120),"sections":[]}
    for section in sections:
        if not isinstance(section,dict) or set(section)!={"heading","text"}:
            raise ValueError("Section invalide")
        result["sections"].append({"heading":clean_text(section["heading"],100),
                                   "text":clean_text(section["text"],1000)})
    return result


def render_revision(path,data,grade,font_path):
    if not features.check("raqm"):
        raise ValueError("Support du texte bidirectionnel absent")
    pdfmetrics.registerFont(TTFont("SchoolUnicode",font_path))
    pdf=Canvas(str(path),pagesize=A4)
    pdf.setTitle("Fiche de révision | "+data["title"])
    width=497
    size=16 if grade=="CP" else 13
    step=size+8
    page=0
    def start():
        nonlocal page
        if page: pdf.showPage()
        page+=1
        pdf.setFillColorRGB(.12,.23,.20)
        pdf.setFont("Helvetica-Bold",12)
        pdf.drawString(49,789,"FICHE DE RÉVISION  /  "+grade)
        pdf.setFont("Helvetica",10)
        pdf.drawRightString(546,32,str(page))
        y=750
        for line in lines_for(data["title"],font_path,20,width):
            draw_line(pdf,line,49,y,width,20,font_path)
            y-=28
        return y-18
    y=start()
    for section in data["sections"]:
        heading=lines_for(section["heading"],font_path,16,width)
        if y-len(heading)*24-step<65:y=start()
        pdf.setFillColorRGB(.15,.39,.30)
        for line in heading:
            draw_line(pdf,line,49,y,width,16,font_path);y-=24
        pdf.setFillColorRGB(.12,.23,.20)
        for line in lines_for(section["text"],font_path,size,width):
            if y<65:y=start()
            draw_line(pdf,line,49,y,width,size,font_path);y-=step
        y-=18
    pdf.save()


def save_revision(root,profile,grade,data,model,font_path=FONT):
    root=Path(root).resolve(strict=True)
    if root.stat().st_uid!=os.getuid() or root.stat().st_mode & 0o077:
        raise PermissionError("Stockage privé requis")
    if grade not in ("CP","CM1"):
        raise ValueError("Niveau invalide")
    folder=Path(tempfile.mkdtemp(prefix="revision-"+grade.lower()+"-",dir=root))
    try:
        render_revision(folder/"revision.pdf",data,grade,font_path)
        (folder/"metadata.json").write_text(json.dumps({"title":data["title"],"model":model,"kind":"revision"},ensure_ascii=False))
        for file in folder.iterdir():file.chmod(0o600)
        with closing(sqlite3.connect(root/"library.sqlite3")) as db,db:
            db.execute("INSERT INTO sheets(profile,folder) VALUES (?,?)",(profile,folder.name))
        return folder
    except Exception:
        shutil.rmtree(folder)
        raise
