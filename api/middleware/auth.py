"""Décorateurs et helpers d'authentification Lab211 pour Flask."""

from __future__ import annotations

import os
from functools import wraps
from typing import Any, Callable, Optional

from flask import g, jsonify, request

from api.services.lab211_auth import Lab211User, resolve_user
from api.services.postgres import is_configured
from api.services.user_repository import user_repo


def get_lab211_user() -> Optional[Lab211User]:
    if hasattr(g, "lab211_user"):
        return g.lab211_user
    user = resolve_user(request)
    g.lab211_user = user
    return user


def admin_ids() -> set[str]:
    """Comptes admin : identifiants Lab211 (champ `id` de la session Lab211, renvoyé en
    `user.lab211_id` par /api/me), séparés par des virgules dans ADMIN_USERS."""
    return {x.strip() for x in os.environ.get("ADMIN_USERS", "").split(",") if x.strip()}


def admin_dev_open() -> bool:
    """Développement local uniquement : ADMIN_DEV_OPEN=1 ouvre les routes admin sans compte."""
    return os.environ.get("ADMIN_DEV_OPEN", "").strip().lower() in {"1", "true", "yes", "on"}


def is_admin(user: Optional[Lab211User]) -> bool:
    return user is not None and user.id in admin_ids()


def require_admin(view: Callable[..., Any]) -> Callable[..., Any]:
    """Contenu « développement » (coulisses RL, avancement du solveur) : admins seulement (403)."""

    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not admin_dev_open() and not is_admin(get_lab211_user()):
            return jsonify({"success": False, "error": "Réservé aux administrateurs"}), 403
        return view(*args, **kwargs)

    return wrapper


def optional_auth(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        get_lab211_user()
        return view(*args, **kwargs)

    return wrapper


def require_auth(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = get_lab211_user()
        if user is None:
            return jsonify({"success": False, "error": "Connexion requise"}), 401
        if not is_configured():
            return jsonify({"success": False, "error": "Base de données indisponible"}), 503
        if not user_repo.ensure_ready():
            return jsonify({"success": False, "error": "Base de données indisponible"}), 503
        g.db_user_id = user_repo.upsert_user(user)
        return view(*args, **kwargs)

    return wrapper
