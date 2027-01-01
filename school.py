"""Atelier scolaire local, sans connexion réseau."""
import argparse
import os
import random
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from contextlib import closing
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

FORMS = {
    "être": ("suis es est sommes êtes sont", "étais étais était étions étiez étaient"),
    "avoir": ("ai as a avons avez ont", "avais avais avait avions aviez avaient"),
    "finir": ("finis finis finit finissons finissez finissent", "finissais finissais finissait finissions finissiez finissaient"),
    "chanter": ("chante chantes chante chantons chantez chantent", "chantais chantais chantait chantions chantiez chantaient"),
}
TENSES = ("présent", "imparfait")


def exercises(seed=None):
    rng = random.Random(seed)
    result = []
    for index, tense in enumerate(TENSES):
        verbs = list(FORMS) + [rng.choice(list(FORMS))]
        rng.shuffle(verbs)
        for verb, person in zip(verbs, rng.sample(range(6), 5)):
            answer = FORMS[verb][index].split()[person]
            pronoun = ["Je", "Tu", "Elle", "Nous", "Vous", "Ils"][person]
            if person == 0 and answer[0] in "aé":
                pronoun = "J’"
            result.append((tense, verb, pronoun, answer))
    return result


def render(path, rows, key=False):
    pdf = Canvas(str(path), pagesize=A4)
    title = "Corrigé" if key else "Évaluation"
    pdf.setTitle(title + " | Conjugaison CM1")
    pdf.setFillColorRGB(.08, .21, .35)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, 786, "FRANÇAIS   /   CM1")
    pdf.drawRightString(545, 786, "1 point par réponse   |   / 10")
    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawString(48, 745, title + " de conjugaison")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(48, 710, "Conjugue chaque verbe au temps indiqué.")
    if not key:
        pdf.drawString(48, 676, "Prénom : ______________________         Date : ______________")
    for n, (tense, verb, subject, answer) in enumerate(rows):
        y = 588 - 45*n - 65*(n//5)
        if n % 5 == 0:
            pdf.setFont("Helvetica-Bold", 16)
            pdf.drawString(48, y+39, tense.capitalize())
        pdf.setFont("Helvetica", 14)
        pdf.drawString(48, y, f"{n+1}.")
        pdf.drawString(85, y, subject)
        pdf.drawString(423, y, f"({verb})")
        if key:
            pdf.setFont("Helvetica-Bold", 14)
            pdf.drawString(85+pdf.stringWidth(subject, "Helvetica", 14)+(0 if subject=="J’" else 4), y, answer)
        else:
            pdf.setStrokeColorRGB(.46,.52,.62)
            pdf.line(140, y-3, 400, y-3)
    pdf.save()


def additions(seed=None):
    pairs = [(a, b) for a in range(1, 10) for b in range(a, 11-a)]
    return sorted(random.Random(seed).sample(pairs, 10), key=sum)


def render_cp(path, rows, key=False):
    pdf = Canvas(str(path), pagesize=A4)
    title = "Corrigé" if key else "Évaluation"
    pdf.setTitle(title + " | Additions CP")
    pdf.setFillColorRGB(.08, .21, .35)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(48, 786, "MATHÉMATIQUES   /   CP")
    pdf.drawRightString(545, 786, "1 point par réponse   |   / 10")
    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawString(48, 739, title + " - Additions jusqu’à 10")
    pdf.setFont("Helvetica", 15)
    pdf.drawString(48, 697, "Calcule. Écris le résultat sur le trait." if not key else "Résultats des dix additions.")
    if not key:
        pdf.drawString(48, 651, "Prénom : ________________       Date : ____________")
    for n, (a, b) in enumerate(rows):
        x, y = 48 + 260*(n % 2), 557 - 102*(n//2)
        pdf.setFont("Helvetica", 13)
        pdf.drawString(x, y+3, f"{n+1}.")
        pdf.setFont("Helvetica-Bold", 23)
        pdf.drawString(x+32, y, f"{a} + {b} =")
        if key:
            pdf.drawString(x+150, y, str(a+b))
        else:
            pdf.line(x+135, y-4, x+214, y-4)
    pdf.save()


def generate(root, profile, seed=None, *, level="CM1"):
    if level not in ("CP", "CM1"):
        raise ValueError("Niveau indisponible")
    make, draw = (additions, render_cp) if level == "CP" else (exercises, render)
    root = Path(root).expanduser().resolve()
    if root.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Choisir un dossier de données extérieur au dépôt.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_mode & 0o077 or root.stat().st_uid != os.getuid():
        raise PermissionError("Un dossier personnel de mode 700 est requis.")
    db = sqlite3.connect(root / "library.sqlite3")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS sheets(profile TEXT, folder TEXT UNIQUE, created TEXT DEFAULT CURRENT_TIMESTAMP)")
        folder = Path(tempfile.mkdtemp(prefix=level.lower()+"-", dir=root))
        rows = make(seed)
        draw(folder/"evaluation.pdf", rows)
        draw(folder/"corrige.pdf", rows, True)
        for path in folder.glob("*.pdf"):
            path.chmod(0o600)
        db.execute("INSERT INTO sheets(profile,folder) VALUES (?,?)", (profile,folder.name))
        db.commit()
        return folder
    finally:
        db.close()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="~/.local/share/schoolassistant")
    parser.add_argument("--profil", default="demo")
    parser.add_argument("--photo", type=Path)
    parser.add_argument("--langue", choices=["fra","heb","fra+heb","eng"], default="fra+heb")
    parser.add_argument("--historique", action="store_true")
    args = parser.parse_args()
    if args.photo:
        subprocess.run(["tesseract", str(args.photo.resolve(strict=True)), "stdout", "-l", args.langue], check=True, timeout=90)
    elif args.historique:
        root = Path(args.data).expanduser().resolve()
        with closing(sqlite3.connect((root/"library.sqlite3").as_uri()+"?mode=ro", uri=True)) as db:
            for stamp, folder in db.execute("SELECT created,folder FROM sheets WHERE profile=? ORDER BY rowid DESC", (args.profil,)):
                print(stamp, root/folder)
    else:
        print(generate(args.data, args.profil))
