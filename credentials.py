"""
credentials.py - Gestion des identifiants et authentification des utilisateurs.
Mots de passe hachés avec SHA-256 + sel configurable par variable d'environnement.
Ne JAMAIS stocker les mots de passe en clair.
"""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# Sel (salt) pour le hachage - configurable via variable d'environnement
_SALT = os.environ.get("HOTEL_SECRET_SALT", "hotel_mada_2024_secure_salt_v2")


def _hash_password(password: str) -> str:
    """Hache un mot de passe avec sha256 + sel.
    En production, un sel unique par utilisateur ou un algorithme comme bcrypt/argon2 est recommandé."""
    salted = f"{_SALT}:{password}:{_SALT}"
    return hashlib.sha256(salted.encode("utf-8")).hexdigest()


# Utilisateurs par défaut configurables via variables d'environnement
USERS: dict[str, dict[str, Any]] = {
    "admin": {
        "password_hash": _hash_password(os.environ.get("HOTEL_ADMIN_PASSWORD", "admin")),
        "display_name": os.environ.get("HOTEL_ADMIN_NAME", "Administrateur"),
        "role": "admin",
    },
    "guest": {
        "password_hash": _hash_password(os.environ.get("HOTEL_GUEST_PASSWORD", "guest")),
        "display_name": os.environ.get("HOTEL_GUEST_NAME", "Invité"),
        "role": "viewer",
    },
}


def validate_credentials(username: str, password: str) -> dict[str, Any] | None:
    """Valide les identifiants d'un utilisateur.
    Retourne les infos utilisateur si valide, None sinon."""
    if not username or not password:
        return None

    username = username.strip()
    user = USERS.get(username)
    if not user:
        return None

    password_hash = _hash_password(password)
    if password_hash == user["password_hash"]:
        return {
            "username": username,
            "display_name": user["display_name"],
            "role": user["role"],
            "authenticated": True,
        }

    return None


def add_user(username: str, password: str, display_name: str, role: str = "viewer") -> bool:
    """Ajoute ou met à jour un utilisateur en mémoire."""
    if not username or not password:
        return False

    username = username.strip()
    USERS[username] = {
        "password_hash": _hash_password(password),
        "display_name": display_name.strip() if display_name else username,
        "role": role,
    }
    return True
