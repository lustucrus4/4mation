"""
Prépare les fichiers du cerveau pour le site (models/cerveau/) : réseau ONNX et livres de
preuves en tableaux triés lus en mémoire partagée (np.load mmap), pour que les workers de
l'API ne chargent pas chacun ~1 Go de dictionnaires Python. Clés empaquetées sur 14 octets
(2 bits par case) : ~100 Mo au total au lieu de ~300 Mo.

  python export_site.py --ck run/champions/gen_017.pt
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np

from common import DATA_DIR

OUT = Path(__file__).resolve().parents[2] / "models" / "cerveau"


def pack_keys(keys: np.ndarray) -> np.ndarray:
    """Clés de livre (n, 51) = 49 cases (0/1/2) + trait + dernier coup -> (n, 14) octets.

    2 bits par case (13 octets) puis (trait - 1) << 6 | dernier coup. Même empaquetage que
    api/services/brain_bot._pack_key : les deux doivent rester identiques.
    """
    n = len(keys)
    cells = np.zeros((n, 52), dtype=np.uint8)
    cells[:, :49] = keys[:, :49]
    c = cells.reshape(n, 13, 4)
    packed = (c[:, :, 0] << 6) | (c[:, :, 1] << 4) | (c[:, :, 2] << 2) | c[:, :, 3]
    tail = ((keys[:, 49].astype(np.uint8) - 1) << 6) | keys[:, 50].astype(np.uint8)
    return np.ascontiguousarray(np.concatenate([packed, tail[:, None]], axis=1).astype(np.uint8))


def sorted_book(src, name):
    d = np.load(src)
    keys = pack_keys(np.ascontiguousarray(d["keys"].astype(np.uint8)))
    order = np.argsort(keys.view(f"V{keys.shape[1]}").ravel(), kind="stable")
    np.save(OUT / f"{name}_cles.npy", keys[order])
    np.save(OUT / f"{name}_coups.npy", d["moves"].astype(np.int8)[order])
    return len(order)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ck", required=True)
    a = ap.parse_args()
    from fast import export_onnx

    OUT.mkdir(parents=True, exist_ok=True)
    onnx = Path(a.ck).with_suffix(".onnx")
    if not onnx.exists():
        export_onnx(a.ck, onnx)
    shutil.copy(onnx, OUT / "cerveau.onnx")
    meta = {"champion": Path(a.ck).stem, "exporte": datetime.now().isoformat(timespec="seconds"),
            "preuves": sorted_book(DATA_DIR / "proofbook.npz", "preuves"),
            "non_perte": sorted_book(DATA_DIR / "nonlossbook.npz", "non_perte")}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(meta)


if __name__ == "__main__":
    main()
