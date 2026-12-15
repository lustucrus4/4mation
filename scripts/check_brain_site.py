"""Vérifie le cerveau côté site : échelle de niveaux, coups, barre (chances X / nul / O), analyse.

Les fichiers du cerveau (models/cerveau ou BRAIN_DIR) ne sont pas dans le dépôt : sans eux
(ex. en CI), seules les vérifications qui n'en ont pas besoin tournent.
"""

import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (str(ROOT), str(ROOT / "script"), str(ROOT / "script" / "brain")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("BRAIN_THREADS", "1")

import numpy as np  # noqa: E402

from api.services import brain_bot  # noqa: E402
from api.services.bot_registry import BotRegistry  # noqa: E402
from game.game_engine import GameEngine  # noqa: E402

failures = 0


def check(cond, label):
    global failures
    print(("  [OK]   " if cond else "  [ÉCHEC] ") + label)
    failures += 0 if cond else 1


print("Sans les fichiers du cerveau :")
# empaquetage des clés de livre : même résultat côté export (vectorisé) et côté API
from export_site import pack_keys  # noqa: E402

rng = np.random.default_rng(1)
keys = np.zeros((200, 51), dtype=np.uint8)
keys[:, :49] = rng.integers(0, 3, (200, 49))
keys[:, 49] = rng.integers(1, 3, 200)
keys[:, 50] = rng.integers(0, 49, 200)
packed = pack_keys(keys)
check(packed.shape == (200, 14), "clé empaquetée sur 14 octets")
check(all(brain_bot._pack_key(bytes(k)) == bytes(p) for k, p in zip(keys, packed)),
      "empaquetage identique à l'export et dans l'API")
check(len({bytes(p) for p in packed}) == len({bytes(k) for k in keys}), "empaquetage sans collision")
w = brain_bot.wdl_p1_of({"exact": True, "moves": [{"win_rate": 0.5}, {"win_rate": 0.0}]}, 2)
check(w == {"p1": 0.0, "draw": 1.0, "p2": 0.0}, "nulle prouvée -> barre 100 % nul")
w = brain_bot.wdl_p1_of({"exact": True, "moves": [{"win_rate": 1.0}]}, 2)
check(w["p2"] == 1.0 and w["p1"] == 0.0, "gain prouvé du joueur 2 -> barre 100 % O")

from api.services.move_explain import explain_best, explain_played  # noqa: E402

eb = np.zeros((7, 7), dtype=np.int8)
eb[3, 1:4] = 1
eb[2, 2] = 2
eb[4, 4] = 2
r = explain_best(eb, 1, (2, 4), (3, 4))
check(r and "gagne tout de suite" in r[0], "explication : victoire immédiate")
r = explain_best(eb, 2, (3, 3), (3, 4))
check(any("Bloque" in x for x in r), "explication : blocage d'un alignement")
r = explain_played(eb, 2, (3, 3), (4, 3), (3, 4))
check(any("gagner tout de suite" in x for x in r) and any("bloquer en (4,5)" in x for x in r),
      "explication du coup joué : laisse gagner, il fallait bloquer")
dt = np.zeros((7, 7), dtype=np.int8)
dt[3, 2] = dt[3, 3] = dt[2, 4] = dt[1, 4] = 1
dt[0, 0] = dt[6, 6] = dt[6, 0] = dt[0, 6] = 2
r = explain_best(dt, 1, None, (3, 4))
check(any("Double menace" in x for x in r) or "gagne tout de suite" in r[0], "explication : double menace")

from datetime import datetime  # noqa: E402

from api.services.user_repository import _serialize_game_detail, _serialize_game_summary  # noqa: E402

row = {"id": 1, "game_mode": "bot", "result": "win", "winner": 2, "move_count": 9,
       "finished_at": datetime(2026, 12, 15), "history": "[]"}
check(_serialize_game_summary(row)["human_color"] == 1, "historique : ancienne partie sans couleur -> human_color 1")
check(_serialize_game_summary({**row, "human_color": 2})["human_color"] == 2
      and _serialize_game_detail({**row, "human_color": 2})["human_color"] == 2,
      "historique : human_color 2 dans la liste et le détail")

if not brain_bot.is_available():
    print("Fichiers du cerveau absents : vérifications du cerveau sautées.")
    sys.exit(1 if failures else 0)

print("Avec le cerveau :")
reg = BotRegistry()
ids = [b["id"] for b in reg.list_bots() if not b.get("adaptive")]
check(ids == [f"brain_{i}" for i in range(1, 6)], "échelle du cerveau : 5 niveaux dans l'ordre")
check([b["name"] for b in reg.list_bots()] == ["Facile", "Intermédiaire", "Difficile", "Hardcore", "Extrême", "Adaptatif"],
      "noms des niveaux")
check(all(reg.is_valid_bot(f"level_{i}") for i in range(1, 7)), "les anciens niveaux restent jouables")
os.environ["BRAIN_LADDER"] = "0"
check([b["id"] for b in reg.list_bots()] == [f"level_{i}" for i in range(1, 7)], "BRAIN_LADDER=0 : ancienne échelle")
del os.environ["BRAIN_LADDER"]

from api.services.elo import bot_elo, bot_level  # noqa: E402

check(ids == [b["id"] for b in reg.list_bots()][:5] and reg.list_bots()[-1]["id"] == "brain_auto",
      "niveau Adaptatif proposé après Extrême")
check(reg.is_valid_bot("brain_auto_1650") and not reg.is_valid_bot("brain_auto_x"), "identifiants Adaptatif")
check(bot_elo("brain_auto_1650") == 1650 and bot_level("brain_auto_1650") == 2 and bot_level("brain_auto_2200") == 5,
      "Elo et niveau du bot Adaptatif")
rr = [reg.auto_config(e).get("random_rate", 0) for e in range(1000, 1950, 50)]
check(all(a >= b for a, b in zip(rr, rr[1:])), "Adaptatif : moins de coups au hasard quand l'Elo monte")
random.seed(4)
illegal, slow, worst = 0, 0, 0.0
for g in range(6):
    eng = GameEngine()
    eng.reset()
    for _ in range(random.randrange(0, 14)):
        if eng.is_terminal():
            break
        eng.step(random.choice(eng.get_valid_actions()))
    if eng.is_terminal():
        continue
    for b in ids:
        t0 = time.perf_counter()
        m = reg.choose_move(b, eng)
        dt = time.perf_counter() - t0
        illegal += m not in eng.get_valid_actions()
        worst = max(worst, dt)
        slow += dt > 2.0
check(illegal == 0, "chaque niveau joue un coup légal")
check(slow == 0, f"aucun coup au-delà de 2 s (pire : {worst:.2f} s)")

# barre : chances bien orientées et cohérentes
b = np.zeros((7, 7), dtype=np.int8)
b[3, 1:4] = 1
b[2, 2] = 2
b[4, 4] = 2
a = brain_bot.analyze_position(b, 1, (2, 4))  # X joue à côté de (2,4) ; (3,4) gagne tout de suite
s = a["wdl_p1"]
check(abs(s["p1"] + s["draw"] + s["p2"] - 1) < 1e-3, "chances X + nul + O = 100 %")
check(a["best_move"] == [3, 4] and s["p1"] > 0.95, "victoire immédiate vue et attribuée à X")
a2 = brain_bot.analyze_position(b, 2, (3, 3))
check(a2["wdl_p1"]["p1"] > 0.5, "même menace vue côté O : la barre favorise encore X")
legal = {(m["row"], m["col"]) for m in a["moves"]}
check(tuple(a["best_move"]) in legal, "meilleur coup parmi les coups proposés")

# revue : une courbe par position, du début à la fin, avec l'issue réelle au bout
from api.services.game_review import build_game_review  # noqa: E402

eng = GameEngine()
eng.reset()
hist = []
while not eng.is_terminal():
    p = int(eng.get_state().current_player)
    m = reg.choose_move("brain_2" if p == 1 else "brain_3", eng)
    hist.append({"index": len(hist) + 1, "player": p, "row": int(m[0]), "col": int(m[1])})
    eng.step(m)
rv = build_game_review(hist, human_color=1)
idx = [g["move_index"] for g in rv["graph"]]
check(idx == list(range(len(hist) + 1)), "courbe de la revue : un point par position (0 à n)")
check(rv["graph"][-1]["exact"] and rv["final_wdl_p1"] is not None, "dernier point = issue réelle")
check(all(g.get("wdl_p1") for g in rv["graph"]), "chaque point porte ses chances X / nul / O")

# puzzles « Mes erreurs » : X laisse passer une victoire immédiate -> puzzle, solution acceptée
from api.services.mistake_puzzles import check_mistake_move, puzzles_from_game  # noqa: E402

from api.services.move_explain import _wins  # noqa: E402

rnd = random.Random(7)
g, win_cells = None, []
for _ in range(500):  # partie au hasard où X rate une victoire immédiate (à partir de son 2e coup)
    eng = GameEngine()
    eng.reset()
    hist = []
    while not eng.is_terminal():
        st = eng.get_state()
        valid = eng.get_valid_actions()
        wins = [m for m in valid if _wins(st.board, m[0], m[1], 1)] if st.current_player == 1 else []
        m = rnd.choice(valid)
        if wins and len(hist) >= 2 and m not in wins:
            g, win_cells, n = hist + [m], wins, len(hist) + 1
            break
        hist.append(m)
        eng.step(m)
    if g:
        break
pz = puzzles_from_game([{"row": r, "col": c} for r, c in g], 1)
p7 = next((p for p in pz if p["move_number"] == n), None)
check(p7 is not None, "puzzle créé là où X a raté la victoire")
if p7:
    ok = check_mistake_move(p7["history"], *win_cells[0])
    ko = check_mistake_move(p7["history"], *g[-1])
    check(ok["correct"] and not ko["correct"], "essai jugé : la victoire est acceptée, le coup joué refusé")
    sol = check_mistake_move(p7["history"], -1, -1, reveal=True)
    check(bool(sol["solution"] and sol["explanation"]), "solution donnée avec son explication")

print("Tout est vert." if not failures else f"{failures} échec(s).")
sys.exit(1 if failures else 0)
