"""Contenu « développement » réservé aux admins : non connecté / non admin -> 403, admin -> 200.

Les routes des workers du solveur (/api/solver/work/*, protégées par jeton) ne sont pas concernées.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "script")]
os.environ.pop("ADMIN_DEV_OPEN", None)
os.environ["ADMIN_USERS"] = "lab-admin-1, lab-admin-2"

from api.app import create_app  # noqa: E402
from api.middleware import auth  # noqa: E402
from api.services.lab211_auth import Lab211User  # noqa: E402

ROUTES = ["/api/rl/status", "/api/rl/metrics", "/api/solver/status", "/api/solver/position/abc"]
failures = 0


def check(cond, label):
    global failures
    print(("  [OK]   " if cond else "  [ÉCHEC] ") + label)
    failures += 0 if cond else 1


app = create_app() if callable(create_app) else create_app
client = app.test_client()
who = {"user": None}
auth.resolve_user = lambda request: who["user"]  # pas d'appel réseau à Lab211

for r in ROUTES:
    check(client.get(r).status_code == 403, f"non connecté -> 403 : {r}")
who["user"] = Lab211User(id="someone", username="x", email="", display_name="x")
for r in ROUTES:
    check(client.get(r).status_code == 403, f"connecté non admin -> 403 : {r}")
who["user"] = Lab211User(id="lab-admin-2", username="a", email="", display_name="a")
for r in ROUTES:
    check(client.get(r).status_code in (200, 404), f"admin -> autorisé : {r}")
check(auth.is_admin(who["user"]) and not auth.is_admin(None), "is_admin")
who["user"] = None
os.environ["ADMIN_DEV_OPEN"] = "1"
check(client.get("/api/rl/status").status_code == 200, "ADMIN_DEV_OPEN=1 (local) -> ouvert")
os.environ.pop("ADMIN_DEV_OPEN")
check(client.get("/api/solver/work/claim").status_code != 403
      or "administrateurs" not in client.get("/api/solver/work/claim").get_data(as_text=True),
      "routes des workers non concernées")
print("Tout est vert." if not failures else f"{failures} échec(s).")
sys.exit(1 if failures else 0)
