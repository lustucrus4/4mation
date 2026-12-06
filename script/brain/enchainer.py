"""
Prolonge la boucle sans arrêter quoi que ce soit : attend que la boucle en cours
(processus donnés par --wait-pids) se termine d'elle-même, puis relance loop.py dans
cette même fenêtre, depuis l'état sauvegardé, jusqu'à l'heure --until.

Pour tout arrêter : fermer cette fenêtre (et celle de la boucle en cours, si elle tourne
encore). Aucun accès réseau.

  python enchainer.py --wait-pids 22040 29200 --until "2026-12-07 03:00"
"""

from __future__ import annotations

import argparse
import ctypes
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def alive(pid: int) -> bool:
    # OpenProcess + GetExitCodeProcess (Windows) : lecture seule
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259  # STILL_ACTIVE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pids", type=int, nargs="+", required=True)
    ap.add_argument("--until", required=True, help='"AAAA-MM-JJ HH:MM" (heure locale)')
    a = ap.parse_args()
    end = datetime.strptime(a.until, "%Y-%m-%d %H:%M")
    print(f"{datetime.now():%H:%M:%S}  J'attends la fin de la boucle en cours (processus {a.wait_pids})...", flush=True)
    while any(alive(p) for p in a.wait_pids):
        time.sleep(20)
    hours = (end - datetime.now()).total_seconds() / 3600
    if hours < 0.3:
        print("Heure de fin déjà atteinte : rien à relancer.", flush=True)
        return
    print(f"{datetime.now():%H:%M:%S}  Boucle précédente terminée. Relance jusqu'à {end:%d/%m %H:%M} ({hours:.2f} h).", flush=True)
    subprocess.call([sys.executable, str(HERE / "loop.py"), "--hours", f"{hours:.2f}"], cwd=str(HERE))
    print(f"{datetime.now():%H:%M:%S}  Boucle de nuit terminée.", flush=True)


if __name__ == "__main__":
    main()
