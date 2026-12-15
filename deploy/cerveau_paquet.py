"""Prépare le paquet du cerveau pour le serveur : models/cerveau -> dist/cerveau_<champion>_<date>.tar.gz

Contenu : réseau ONNX + livres empaquetés + meta.json (avec l'empreinte SHA-256 de chaque
fichier). Rien n'est envoyé : le paquet est seulement créé en local.

  .venv\\Scripts\\python.exe deploy/cerveau_paquet.py
"""

import hashlib
import json
import tarfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "models" / "cerveau"
FILES = ["cerveau.onnx", "preuves_cles.npy", "preuves_coups.npy", "non_perte_cles.npy", "non_perte_coups.npy"]


def main():
    meta = json.loads((SRC / "meta.json").read_text(encoding="utf-8"))
    meta["sha256"] = {f: hashlib.sha256((SRC / f).read_bytes()).hexdigest() for f in FILES}
    out = ROOT / "dist" / f"cerveau_{meta['champion']}_{date.today():%Y%m%d}.tar.gz"
    out.parent.mkdir(exist_ok=True)
    tmp_meta = out.with_suffix(".meta.json")
    tmp_meta.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    with tarfile.open(out, "w:gz") as tar:
        for f in FILES:
            tar.add(SRC / f, arcname=f)
        tar.add(tmp_meta, arcname="meta.json")
    tmp_meta.unlink()
    print(f"{out}  ({out.stat().st_size / 1e6:.0f} Mo)")


if __name__ == "__main__":
    main()
