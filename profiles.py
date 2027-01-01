"""Private profile registry and level-specific worksheet generation."""
import argparse
import json
import os
import stat
from pathlib import Path
from school import generate


def profiles(path):
    path = Path(path).expanduser().absolute()
    for entry, kind in [(path.parent, stat.S_ISDIR), (path, stat.S_ISREG)]:
        st = entry.lstat()
        if not kind(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise PermissionError("Répertoire privé 700 et fichier privé 600 requis")
    if path.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Conserver les profils hors du dépôt")
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("Liste de profils attendue")
    result = {}
    for item in records:
        name, level = item["name"], item["level"]
        if not isinstance(name, str) or not name.isprintable() or not name.strip():
            raise ValueError("Pseudonyme invalide")
        name = name.strip().casefold()
        if name in result or level not in ("CP", "CM1"):
            raise ValueError("Doublon ou niveau indisponible")
        result[name] = level
    return result


def worksheet(config, profile, data):
    key = profile.strip().casefold()
    levels = profiles(config)
    if key not in levels:
        raise ValueError("Profil inconnu")
    return generate(data, key, level=levels[key])


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--profil", required=True)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    print(worksheet(args.config, args.profil, args.data))
