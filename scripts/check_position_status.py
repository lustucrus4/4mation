"""Vérifie le statut prouvé d'une position (tablebase_lookup._enrich_analysis_meta).

Le statut décrit la valeur de la position, c'est-à-dire celle du MEILLEUR coup :
une position nulle où un seul coup perd reste « nulle prouvée », pas « perdante ».
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "script")):
    if p not in sys.path:
        sys.path.insert(0, p)

from api.services.tablebase_lookup import get_tablebase_lookup  # noqa: E402

failures = 0


def check(cond, label):
    global failures
    print(("  [OK]   " if cond else "  [ÉCHEC] ") + label)
    failures += 0 if cond else 1


def status(rates, exact=True):
    a = {"exact": exact, "moves": [{"row": 0, "col": i, "win_rate": r} for i, r in enumerate(rates)]}
    return get_tablebase_lookup()._enrich_analysis_meta(a)["position_status"]


print("Statut prouvé d'une position :")
check(status([0.5, 0.5, 0.0]) == "proven_draw", "nulle avec un coup perdant -> nulle prouvée")
check(status([0.5, 0.5, 0.5]) == "proven_draw", "tous les coups nuls -> nulle prouvée")
check(status([1.0, 0.5, 0.0]) == "proven_winning", "un coup gagnant -> gagnante prouvée")
check(status([0.0, 0.0, 0.0]) == "proven_losing", "tous les coups perdent -> perdante prouvée")
check(status([0.5, 0.0], exact=False) == "estimated", "analyse non exacte -> estimée")
check(status([0.62, 0.0]) == "estimated", "meilleur coup ni gagnant ni nul exact -> estimée")

print("Tout est vert." if not failures else f"{failures} échec(s).")
sys.exit(1 if failures else 0)
