"""
db.py - Module CRUD SQLite pour l'application de gestion hôtelière
Gère les chambres, réservations, occupations et journal des actions.
Toutes les opérations incluent la validation des contraintes métier et la traçabilité.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)

# ===================== CHEMINS ET CONFIGURATION =====================

DB_PATH = os.environ.get(
    "HOTEL_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotel.db"),
)
EXPORTS_DIR = os.environ.get(
    "HOTEL_EXPORTS_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports"),
)
LOGS_DIR = os.environ.get(
    "HOTEL_LOGS_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"),
)

# Whitelist pour prévenir l'injection SQL
VALID_TABLES = frozenset({"chambres", "reservations", "occupations", "journal_actions"})


# ===================== UTILITAIRE FORMAT DATE =====================

def format_date_fr(date_str: str | None) -> str:
    """Formate une date en format français dd/mm/yyyy hh:mm:ss.
    Accepte les formats : YYYY-MM-DD, YYYY-MM-DD HH:MM:SS, ou vide."""
    if not date_str:
        return ""
    try:
        if len(date_str) >= 19:
            dt = datetime.strptime(date_str[:19], "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%d/%m/%Y %H:%M:%S")
        elif len(date_str) >= 10:
            dt = datetime.strptime(date_str[:10], "%Y-%m-%d")
            return dt.strftime("%d/%m/%Y 00:00:00")
        return str(date_str)
    except (ValueError, TypeError):
        return str(date_str)


# ===================== CONNEXION & INITIALISATION =====================

def get_connection() -> sqlite3.Connection:
    """Retourne une connexion SQLite avec timeout et FK activées."""
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_dirs() -> None:
    """Crée les répertoires nécessaires s'ils n'existent pas."""
    for directory in (EXPORTS_DIR, LOGS_DIR):
        os.makedirs(directory, exist_ok=True)


def ensure_db() -> None:
    """Crée la base de données et les tables si elles n'existent pas.
    Insère les données fictives au premier lancement."""
    ensure_dirs()

    db_exists = os.path.exists(DB_PATH)

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Table chambres
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chambres (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero TEXT UNIQUE NOT NULL,
                type TEXT DEFAULT 'Standard',
                prix REAL NOT NULL DEFAULT 0.0,
                etat TEXT DEFAULT 'libre',
                etat_date TEXT,
                etat_commentaire TEXT
            )
        """)

        # Table reservations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chambre_id INTEGER NOT NULL,
                client_nom TEXT NOT NULL,
                client_cin TEXT DEFAULT '',
                date_entree TEXT NOT NULL,
                date_sortie TEXT NOT NULL,
                statut TEXT DEFAULT 'active',
                paiement_confirme INTEGER DEFAULT 0,
                montant REAL DEFAULT 0.0,
                date_creation TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chambre_id) REFERENCES chambres(id) ON DELETE CASCADE
            )
        """)

        # Table occupations
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS occupations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chambre_id INTEGER NOT NULL,
                client_nom TEXT NOT NULL,
                client_cin TEXT NOT NULL,
                date_entree TEXT NOT NULL,
                date_sortie TEXT,
                statut TEXT DEFAULT 'en_cours',
                montant REAL DEFAULT 0.0,
                date_creation TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chambre_id) REFERENCES chambres(id) ON DELETE CASCADE
            )
        """)

        # Table journal_actions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS journal_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                utilisateur TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT DEFAULT '',
                date_heure TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

        # Migrations si la BDD existait déjà
        if db_exists:
            _ensure_journal_table(conn)
            _ensure_occupation_montant(conn)

        # Vérifier si les données doivent être initialisées
        nb_chambres = cursor.execute("SELECT COUNT(*) as cnt FROM chambres").fetchone()["cnt"]
        if nb_chambres == 0:
            _insert_seed_data(cursor, conn)

    except Exception as e:
        conn.rollback()
        logger.error("Erreur création base de données : %s", e)
        raise
    finally:
        conn.close()


def _ensure_journal_table(conn: sqlite3.Connection | None = None) -> None:
    """Migration : ajoute la table journal_actions si absente."""
    close_after = False
    if conn is None:
        conn = get_connection()
        close_after = True
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='journal_actions'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE journal_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    utilisateur TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    date_heure TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
    except Exception as e:
        logger.error("Erreur migration journal_actions : %s", e)
    finally:
        if close_after:
            conn.close()


def _ensure_occupation_montant(conn: sqlite3.Connection | None = None) -> None:
    """Migration : ajoute le champ montant à occupations si absent."""
    close_after = False
    if conn is None:
        conn = get_connection()
        close_after = True
    try:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(occupations)").fetchall()]
        if "montant" not in columns:
            conn.execute("ALTER TABLE occupations ADD COLUMN montant REAL DEFAULT 0.0")
            conn.commit()
    except Exception as e:
        logger.error("Erreur migration montant occupations : %s", e)
    finally:
        if close_after:
            conn.close()


def _insert_seed_data(cursor: sqlite3.Cursor, conn: sqlite3.Connection) -> None:
    """Insère les 10 chambres et les données fictives."""
    today = datetime.today()
    first_day_month = today.replace(day=1)
    first_day_prev = (first_day_month - timedelta(days=1)).replace(day=1)

    # 10 chambres
    chambres_data = [
        ("101", "Standard", 120000),
        ("102", "Standard", 120000),
        ("103", "Standard", 130000),
        ("201", "Supérieure", 180000),
        ("202", "Supérieure", 180000),
        ("203", "Supérieure", 190000),
        ("301", "Luxe", 250000),
        ("302", "Luxe", 250000),
        ("303", "Suite", 350000),
        ("304", "Suite", 380000),
    ]

    chambre_ids = {}
    for numero, ctype, prix in chambres_data:
        cursor.execute(
            "INSERT INTO chambres (numero, type, prix, etat) VALUES (?, ?, ?, 'libre')",
            (numero, ctype, prix),
        )
        chambre_ids[numero] = cursor.lastrowid

    # 9 réservations fictives
    clients = [
        ("Rakoto Jean", "CIN001"),
        ("Rabe Marie", "CIN002"),
        ("Rasoa Pierre", "CIN003"),
        ("Andry Soa", "CIN004"),
        ("Faly Nomena", "CIN005"),
        ("Hery Tiana", "CIN006"),
        ("Nirina Rina", "CIN007"),
        ("Kanto Aina", "CIN008"),
        ("Lova Haja", "CIN009"),
    ]

    reservations_data = [
        # Mois précédent - réservations terminées
        ("101", clients[0][0], clients[0][1],
         (first_day_prev + timedelta(days=2)).strftime("%Y-%m-%d"),
         (first_day_prev + timedelta(days=5)).strftime("%Y-%m-%d"),
         "terminee", 1, 120000 * 3),
        ("102", clients[1][0], clients[1][1],
         (first_day_prev + timedelta(days=5)).strftime("%Y-%m-%d"),
         (first_day_prev + timedelta(days=8)).strftime("%Y-%m-%d"),
         "terminee", 1, 180000 * 3),
        ("201", clients[2][0], clients[2][1],
         (first_day_prev + timedelta(days=10)).strftime("%Y-%m-%d"),
         (first_day_prev + timedelta(days=14)).strftime("%Y-%m-%d"),
         "terminee", 0, 180000 * 4),
        # Mois en cours - réservations actives
        ("103", clients[3][0], clients[3][1],
         (first_day_month + timedelta(days=1)).strftime("%Y-%m-%d"),
         (first_day_month + timedelta(days=4)).strftime("%Y-%m-%d"),
         "active", 1, 130000 * 3),
        ("202", clients[4][0], clients[4][1],
         (first_day_month + timedelta(days=3)).strftime("%Y-%m-%d"),
         (first_day_month + timedelta(days=7)).strftime("%Y-%m-%d"),
         "active", 0, 180000 * 4),
        ("301", clients[5][0], clients[5][1],
         today.strftime("%Y-%m-%d"),
         (today + timedelta(days=3)).strftime("%Y-%m-%d"),
         "active", 1, 250000 * 3),
        ("302", clients[6][0], clients[6][1],
         today.strftime("%Y-%m-%d"),
         (today + timedelta(days=2)).strftime("%Y-%m-%d"),
         "active", 0, 250000 * 2),
        ("303", clients[7][0], clients[7][1],
         (today + timedelta(days=2)).strftime("%Y-%m-%d"),
         (today + timedelta(days=6)).strftime("%Y-%m-%d"),
         "active", 1, 350000 * 4),
        ("304", clients[8][0], clients[8][1],
         (today + timedelta(days=5)).strftime("%Y-%m-%d"),
         (today + timedelta(days=8)).strftime("%Y-%m-%d"),
         "active", 0, 380000 * 3),
    ]

    for numero_chambre, nom, cin, entree, sortie, statut, paiement, montant in reservations_data:
        cid = chambre_ids[numero_chambre]
        cursor.execute(
            """INSERT INTO reservations
               (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, paiement_confirme, montant)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (cid, nom, cin, entree, sortie, statut, paiement, montant),
        )

    # Mettre les chambres avec réservation active en état 'reservee'
    for numero_chambre, cid in chambre_ids.items():
        active_res = cursor.execute(
            "SELECT COUNT(*) as cnt FROM reservations WHERE chambre_id = ? AND statut = 'active'",
            (cid,)
        ).fetchone()["cnt"]
        if active_res > 0:
            cursor.execute("UPDATE chambres SET etat = 'reservee' WHERE id = ? AND etat = 'libre'", (cid,))

    # 2 occupations en cours avec date de sortie prévue pour une bonne traçabilité et visibilité
    id_301 = chambre_ids["301"]
    id_302 = chambre_ids["302"]
    sortie_301 = (today + timedelta(days=3)).strftime("%Y-%m-%d")
    sortie_302 = (today + timedelta(days=2)).strftime("%Y-%m-%d")

    cursor.execute(
        """INSERT INTO occupations
           (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, montant)
           VALUES (?, ?, ?, ?, ?, 'en_cours', ?)""",
        (id_301, "Hery Tiana", "CIN006", today.strftime("%Y-%m-%d"), sortie_301, 250000 * 3),
    )
    cursor.execute("UPDATE chambres SET etat = 'occupee' WHERE id = ?", (id_301,))

    cursor.execute(
        """INSERT INTO occupations
           (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, montant)
           VALUES (?, ?, ?, ?, ?, 'en_cours', ?)""",
        (id_302, "Nirina Rina", "CIN007", today.strftime("%Y-%m-%d"), sortie_302, 250000 * 2),
    )
    cursor.execute("UPDATE chambres SET etat = 'occupee' WHERE id = ?", (id_302,))

    conn.commit()


# ===================== CHAMBRES =====================

def get_all_chambres() -> list[dict[str, Any]]:
    """Retourne toutes les chambres."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM chambres ORDER BY numero").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_chambre_by_id(chambre_id: int) -> dict[str, Any] | None:
    """Retourne une chambre par son ID."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_chambres_by_etat(etat: str) -> list[dict[str, Any]]:
    """Retourne les chambres filtrées par état."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM chambres WHERE etat = ? ORDER BY numero", (etat,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_chambres_disponibles() -> list[dict[str, Any]]:
    """Retourne les chambres libres."""
    return get_chambres_by_etat("libre")


def ajouter_chambre(numero: str, ctype: str, prix: float) -> tuple[bool, str]:
    """Ajoute une nouvelle chambre."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO chambres (numero, type, prix, etat) VALUES (?, ?, ?, 'libre')",
            (numero, ctype, prix),
        )
        conn.commit()
        return True, "Chambre ajoutée avec succès."
    except sqlite3.IntegrityError:
        return False, f"Le numéro de chambre '{numero}' existe déjà."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur ajout chambre : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def modifier_chambre(chambre_id: int, numero: str, ctype: str, prix: float) -> tuple[bool, str]:
    """Modifie une chambre existante."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE chambres SET numero = ?, type = ?, prix = ? WHERE id = ?",
            (numero, ctype, prix, chambre_id),
        )
        conn.commit()
        return True, "Chambre modifiée avec succès."
    except sqlite3.IntegrityError:
        return False, f"Le numéro de chambre '{numero}' est déjà utilisé."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur modification chambre : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def modifier_prix_chambre(chambre_id: int, nouveau_prix: float) -> tuple[bool, str]:
    """Modifie le prix d'une chambre."""
    if nouveau_prix <= 0:
        return False, "Le prix doit être strictement positif."
    conn = get_connection()
    try:
        conn.execute("UPDATE chambres SET prix = ? WHERE id = ?", (nouveau_prix, chambre_id))
        conn.commit()
        return True, "Prix modifié avec succès."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur modification prix : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def supprimer_chambre(chambre_id: int) -> tuple[bool, str]:
    """Supprime une chambre (uniquement si libre)."""
    conn = get_connection()
    try:
        chambre = conn.execute("SELECT etat FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."
        if chambre["etat"] != "libre":
            return False, "Impossible de supprimer une chambre qui n'est pas libre."
        conn.execute("DELETE FROM chambres WHERE id = ?", (chambre_id,))
        conn.commit()
        return True, "Chambre supprimée avec succès."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur suppression chambre : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


# ===================== RÉSERVATIONS =====================

def get_all_reservations() -> list[dict[str, Any]]:
    """Retourne toutes les réservations avec informations de la chambre."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT r.*, c.numero, c.type, c.prix
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            ORDER BY r.date_creation DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_reservations_actives() -> list[dict[str, Any]]:
    """Retourne les réservations actives."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT r.*, c.numero, c.type, c.prix
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            WHERE r.statut = 'active'
            ORDER BY r.date_entree
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_all_reservations_with_traceability() -> list[dict[str, Any]]:
    """Retourne TOUTES les réservations (actives, terminées, annulées) pour export."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT r.*, c.numero, c.type, c.prix
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            ORDER BY r.date_creation DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def verifier_chevauchement(
    chambre_id: int, date_entree: str, date_sortie: str, exclude_res_id: int | None = None
) -> tuple[bool, str]:
    """Vérifie s'il y a un chevauchement de réservation.
    Retourne (conflit, message)."""
    conn = get_connection()
    try:
        query = """
            SELECT * FROM reservations
            WHERE chambre_id = ? AND statut = 'active'
            AND date_entree < ? AND date_sortie > ?
        """
        params: list[Any] = [chambre_id, date_sortie, date_entree]
        if exclude_res_id:
            query += " AND id != ?"
            params.append(exclude_res_id)

        conflicts = conn.execute(query, params).fetchall()
        if conflicts:
            nums = ", ".join([
                f"Rés. #{r['id']} ({r['client_nom']}: {r['date_entree']}→{r['date_sortie']})"
                for r in conflicts
            ])
            return True, f"Conflit de réservation : {nums}"
        return False, ""
    finally:
        conn.close()


def creer_reservation(
    chambre_id: int,
    client_nom: str,
    client_cin: str,
    date_entree: str,
    date_sortie: str,
    montant: float,
    paiement_confirme: bool = False,
) -> tuple[bool, str]:
    """Crée une nouvelle réservation après validation métier."""
    today_str = datetime.today().strftime("%Y-%m-%d")
    date_entree_date = date_entree[:10] if date_entree and len(date_entree) >= 10 else date_entree
    date_sortie_date = date_sortie[:10] if date_sortie and len(date_sortie) >= 10 else date_sortie

    if date_entree_date < today_str:
        return False, "La date d'entrée ne peut pas être dans le passé."
    if date_entree_date >= date_sortie_date:
        return False, "La date d'entrée doit être antérieure à la date de sortie."

    if client_cin and not valider_cin(client_cin):
        return False, "CIN invalide : minimum 5 caractères alphanumériques."

    chevauchement, msg = verifier_chevauchement(chambre_id, date_entree, date_sortie)
    if chevauchement:
        return False, msg

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO reservations
               (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, paiement_confirme, montant)
               VALUES (?, ?, ?, ?, ?, 'active', ?, ?)""",
            (chambre_id, client_nom, client_cin, date_entree, date_sortie,
             1 if paiement_confirme else 0, montant),
        )

        chambre = conn.execute("SELECT etat FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if chambre and chambre["etat"] == "libre":
            conn.execute("UPDATE chambres SET etat = 'reservee' WHERE id = ?", (chambre_id,))

        conn.commit()
        return True, "Réservation créée avec succès."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur création réservation : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def annuler_reservation(reservation_id: int, utilisateur: str = "system") -> tuple[bool, str]:
    """Annule une réservation active et ajuste l'état de la chambre."""
    conn = get_connection()
    try:
        reservation = conn.execute(
            "SELECT * FROM reservations WHERE id = ? AND statut = 'active'",
            (reservation_id,),
        ).fetchone()

        if not reservation:
            return False, "Réservation introuvable ou déjà traitée."

        conn.execute("UPDATE reservations SET statut = 'annulee' WHERE id = ?", (reservation_id,))

        # Vérifier s'il reste d'autres réservations actives pour cette chambre
        autres = conn.execute(
            "SELECT COUNT(*) as cnt FROM reservations WHERE chambre_id = ? AND statut = 'active' AND id != ?",
            (reservation["chambre_id"], reservation_id),
        ).fetchone()

        if autres["cnt"] == 0:
            chambre = conn.execute("SELECT etat FROM chambres WHERE id = ?", (reservation["chambre_id"],)).fetchone()
            if chambre and chambre["etat"] == "reservee":
                conn.execute("UPDATE chambres SET etat = 'libre' WHERE id = ?", (reservation["chambre_id"],))

        enregistrer_action(
            utilisateur,
            "annulation",
            f"Réservation #{reservation_id} annulée (chambre {reservation['chambre_id']}, client {reservation['client_nom']})",
            conn=conn,
        )

        conn.commit()
        return True, "Réservation annulée avec succès."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur annulation réservation : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


# ===================== OCCUPATIONS =====================

def get_all_occupations() -> list[dict[str, Any]]:
    """Retourne toutes les occupations."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT o.*, c.numero, c.type, c.prix
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            ORDER BY o.date_creation DESC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_occupations_en_cours() -> list[dict[str, Any]]:
    """Retourne les occupations en cours."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT o.*, c.numero, c.type, c.prix
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE o.statut = 'en_cours'
            ORDER BY o.date_entree
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def creer_occupation(
    chambre_id: int,
    client_nom: str,
    client_cin: str,
    date_entree: str,
    montant: float,
    utilisateur: str = "system",
    date_sortie: str | None = None,
) -> tuple[bool, str]:
    """Crée une occupation (check-in direct sans réservation préalable).
    date_sortie représente la date de départ prévue."""
    if not valider_cin(client_cin):
        return False, "CIN invalide : minimum 5 caractères alphanumériques."

    if not client_nom or not client_nom.strip():
        return False, "Le nom du client est obligatoire."

    conn = get_connection()
    try:
        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."

        if chambre["etat"] not in ("libre", "reservee"):
            return False, f"La chambre {chambre['numero']} n'est pas disponible (état : {chambre['etat']})."

        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO occupations
               (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, montant)
               VALUES (?, ?, ?, ?, ?, 'en_cours', ?)""",
            (chambre_id, client_nom.strip(), client_cin.strip(), date_entree, date_sortie, montant),
        )

        conn.execute("UPDATE chambres SET etat = 'occupee' WHERE id = ?", (chambre_id,))

        enregistrer_action(
            utilisateur,
            "checkin",
            f"Check-in direct chambre {chambre['numero']}, client {client_nom.strip()}",
            conn=conn,
        )

        conn.commit()
        return True, f"Check-in effectué pour {client_nom.strip()} en chambre {chambre['numero']}."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur création occupation : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def checkin_from_reservation(reservation_id: int, utilisateur: str = "system") -> tuple[bool, str]:
    """Effectue un check-in à partir d'une réservation active."""
    conn = get_connection()
    try:
        reservation = conn.execute(
            "SELECT * FROM reservations WHERE id = ? AND statut = 'active'",
            (reservation_id,),
        ).fetchone()

        if not reservation:
            return False, "Réservation introuvable ou déjà traitée."

        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (reservation["chambre_id"],)).fetchone()
        if not chambre:
            return False, "Chambre associée introuvable."

        if chambre["etat"] == "occupee":
            return False, f"La chambre {chambre['numero']} est déjà occupée."

        montant = reservation["montant"]
        date_sortie_prevue = reservation["date_sortie"]

        conn.execute(
            """INSERT INTO occupations
               (chambre_id, client_nom, client_cin, date_entree, date_sortie, statut, montant)
               VALUES (?, ?, ?, ?, ?, 'en_cours', ?)""",
            (reservation["chambre_id"], reservation["client_nom"],
             reservation["client_cin"], reservation["date_entree"],
             date_sortie_prevue, montant),
        )

        conn.execute("UPDATE chambres SET etat = 'occupee' WHERE id = ?", (reservation["chambre_id"],))
        conn.execute("UPDATE reservations SET statut = 'terminee' WHERE id = ?", (reservation_id,))

        enregistrer_action(
            utilisateur,
            "checkin",
            f"Check-in depuis réservation #{reservation_id}, chambre {chambre['numero']}, client {reservation['client_nom']}",
            conn=conn,
        )

        conn.commit()
        return True, f"Check-in effectué pour {reservation['client_nom']} en chambre {chambre['numero']}."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur check-in réservation : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def liberer_chambre(chambre_id: int, utilisateur: str = "system") -> tuple[bool, str]:
    """Libère une chambre occupée (check-out) et recalcule le montant final."""
    conn = get_connection()
    try:
        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."
        if chambre["etat"] != "occupee":
            return False, f"La chambre {chambre['numero']} n'est pas occupée."

        today = datetime.today().strftime("%Y-%m-%d")
        now_full = datetime.today().strftime("%Y-%m-%d %H:%M:%S")

        occupation = conn.execute(
            "SELECT * FROM occupations WHERE chambre_id = ? AND statut = 'en_cours'",
            (chambre_id,),
        ).fetchone()

        if occupation:
            date_entree = datetime.strptime(occupation["date_entree"][:10], "%Y-%m-%d")
            date_sortie = datetime.strptime(today, "%Y-%m-%d")
            nb_nuits = max(1, (date_sortie - date_entree).days)
            montant_reel = nb_nuits * chambre["prix"]

            conn.execute(
                "UPDATE occupations SET statut = 'terminee', date_sortie = ?, montant = ? WHERE id = ?",
                (now_full, montant_reel, occupation["id"]),
            )

        conn.execute("UPDATE chambres SET etat = 'libre' WHERE id = ?", (chambre_id,))

        enregistrer_action(
            utilisateur,
            "checkout",
            f"Check-out chambre {chambre['numero']}",
            conn=conn,
        )

        conn.commit()
        return True, f"Chambre {chambre['numero']} libérée avec succès."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur libération chambre : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


# ===================== MAINTENANCE & NETTOYAGE =====================

def mettre_en_maintenance(chambre_id: int, commentaire: str = "", utilisateur: str = "system") -> tuple[bool, str]:
    """Met une chambre en maintenance si elle n'est pas occupée ou avec réservation future."""
    conn = get_connection()
    try:
        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."
        if chambre["etat"] == "occupee":
            return False, f"Impossible : la chambre {chambre['numero']} est actuellement occupée."

        today = datetime.today().strftime("%Y-%m-%d")
        reservations_futures = conn.execute(
            """SELECT * FROM reservations
               WHERE chambre_id = ? AND statut = 'active' AND date_sortie > ?""",
            (chambre_id, today),
        ).fetchall()

        if reservations_futures:
            details = ", ".join([
                f"#{r['id']} ({r['client_nom']}: {r['date_entree']}→{r['date_sortie']})"
                for r in reservations_futures
            ])
            return False, f"Impossible : réservations actives existantes - {details}. Annulez-les d'abord."

        now_dt = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE chambres SET etat = 'maintenance', etat_date = ?, etat_commentaire = ? WHERE id = ?",
            (now_dt, commentaire[:200], chambre_id),
        )

        enregistrer_action(
            utilisateur,
            "maintenance",
            f"Chambre {chambre['numero']} mise en maintenance. Commentaire : {commentaire[:200]}",
            conn=conn,
        )

        conn.commit()
        return True, f"Chambre {chambre['numero']} mise en maintenance."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur mise en maintenance : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def mettre_en_nettoyage(chambre_id: int, commentaire: str = "", utilisateur: str = "system") -> tuple[bool, str]:
    """Met une chambre en nettoyage si elle n'est pas occupée ou avec réservation future."""
    conn = get_connection()
    try:
        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."
        if chambre["etat"] == "occupee":
            return False, f"Impossible : la chambre {chambre['numero']} est actuellement occupée."

        today = datetime.today().strftime("%Y-%m-%d")
        reservations_futures = conn.execute(
            """SELECT * FROM reservations
               WHERE chambre_id = ? AND statut = 'active' AND date_sortie > ?""",
            (chambre_id, today),
        ).fetchall()

        if reservations_futures:
            details = ", ".join([
                f"#{r['id']} ({r['client_nom']}: {r['date_entree']}→{r['date_sortie']})"
                for r in reservations_futures
            ])
            return False, f"Impossible : réservations actives existantes - {details}. Annulez-les d'abord."

        now_dt = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE chambres SET etat = 'nettoyage', etat_date = ?, etat_commentaire = ? WHERE id = ?",
            (now_dt, commentaire[:200], chambre_id),
        )

        enregistrer_action(
            utilisateur,
            "nettoyage",
            f"Chambre {chambre['numero']} mise en nettoyage. Commentaire : {commentaire[:200]}",
            conn=conn,
        )

        conn.commit()
        return True, f"Chambre {chambre['numero']} mise en nettoyage."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur mise en nettoyage : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def remettre_libre(chambre_id: int, utilisateur: str = "system") -> tuple[bool, str]:
    """Remet une chambre en état libre (ou réservée si une réservation active existe)."""
    conn = get_connection()
    try:
        chambre = conn.execute("SELECT * FROM chambres WHERE id = ?", (chambre_id,)).fetchone()
        if not chambre:
            return False, "Chambre introuvable."
        if chambre["etat"] not in ("maintenance", "nettoyage"):
            return False, "La chambre n'est pas en maintenance ni en nettoyage."

        today = datetime.today().strftime("%Y-%m-%d")
        res_active = conn.execute(
            """SELECT COUNT(*) as cnt FROM reservations
               WHERE chambre_id = ? AND statut = 'active' AND date_sortie > ?""",
            (chambre_id, today),
        ).fetchone()["cnt"]

        nouvel_etat = "reservee" if res_active > 0 else "libre"

        conn.execute(
            "UPDATE chambres SET etat = ?, etat_date = NULL, etat_commentaire = NULL WHERE id = ?",
            (nouvel_etat, chambre_id),
        )

        debut_activite = chambre["etat_date"] if chambre["etat_date"] else ""
        fin_activite = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        enregistrer_action(
            utilisateur,
            "liberation_maintenance",
            f"Chambre {chambre['numero']} remise en libre (était {chambre['etat']}) | DEBUT:{debut_activite} | FIN:{fin_activite}",
            conn=conn,
        )

        conn.commit()
        return True, f"Chambre {chambre['numero']} remise en libre."
    except Exception as e:
        conn.rollback()
        logger.error("Erreur remise en libre : %s", e)
        return False, f"Erreur : {e}"
    finally:
        conn.close()


# ===================== NOTIFICATIONS & TÂCHES DU JOUR =====================

def get_arrivees_today() -> list[dict[str, Any]]:
    """Retourne les réservations avec date_entree = aujourd'hui (arrivées du jour)."""
    today = datetime.today().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT r.*, c.numero, c.type, c.prix
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            WHERE date(r.date_entree) = ? AND r.statut = 'active'
            ORDER BY c.numero
        """, (today,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_departs_today() -> list[dict[str, Any]]:
    """Retourne les réservations + occupations avec date_sortie = aujourd'hui (départs du jour)."""
    today = datetime.today().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        result = []
        # Réservations dont la date de sortie est aujourd'hui
        res_rows = conn.execute("""
            SELECT r.*, c.numero, c.type
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            WHERE date(r.date_sortie) = ? AND r.statut = 'active'
        """, (today,)).fetchall()
        for r in res_rows:
            result.append({**dict(r), "source": "reservation"})

        # Occupations dont la date de sortie est aujourd'hui
        occ_rows = conn.execute("""
            SELECT o.*, c.numero, c.type
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE date(o.date_sortie) = ? AND o.statut = 'en_cours'
        """, (today,)).fetchall()
        for r in occ_rows:
            result.append({**dict(r), "source": "occupation"})

        return result
    finally:
        conn.close()


def get_rooms_to_release_today() -> int:
    """Retourne le nombre de chambres distinctes à libérer aujourd'hui."""
    departs = get_departs_today()
    chambre_ids = {d.get("chambre_id") for d in departs if d.get("chambre_id")}
    return len(chambre_ids)


# ===================== JOURNAL DES ACTIONS =====================

def enregistrer_action(
    utilisateur: str, action: str, details: str = "", conn: sqlite3.Connection | None = None
) -> None:
    """Enregistre une action dans le journal d'audit."""
    close_after = False
    if conn is None:
        conn = get_connection()
        close_after = True
    try:
        conn.execute(
            "INSERT INTO journal_actions (utilisateur, action, details) VALUES (?, ?, ?)",
            (utilisateur, action, details),
        )
        if close_after:
            conn.commit()
    except Exception as e:
        logger.error("Erreur journalisation : %s", e)
    finally:
        if close_after:
            conn.close()


def get_journal_actions(limite: int = 100) -> list[dict[str, Any]]:
    """Retourne les dernières actions du journal d'audit."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM journal_actions ORDER BY date_heure DESC LIMIT ?",
            (limite,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ===================== VALIDATION =====================

def valider_cin(cin: str | None) -> bool:
    """Validation CIN : longueur >= 5, alphanumérique uniquement."""
    if not cin or len(cin) < 5:
        return False
    return bool(re.match(r'^[A-Za-z0-9]+$', cin))


# ===================== ADMINISTRATION DANGEREUSE =====================

def supprimer_toutes_reservations(utilisateur: str = "system") -> tuple[bool, str]:
    """Supprime toutes les réservations et réinitialise les chambres réservées."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM reservations")
        conn.execute("UPDATE chambres SET etat = 'libre' WHERE etat = 'reservee'")
        enregistrer_action(utilisateur, "suppression", "Toutes les réservations supprimées", conn=conn)
        conn.commit()
        return True, "Toutes les réservations ont été supprimées."
    except Exception as e:
        conn.rollback()
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def supprimer_toutes_occupations(utilisateur: str = "system") -> tuple[bool, str]:
    """Supprime toutes les occupations et libère les chambres occupées."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM occupations")
        conn.execute("UPDATE chambres SET etat = 'libre' WHERE etat = 'occupee'")
        enregistrer_action(utilisateur, "suppression", "Toutes les occupations supprimées", conn=conn)
        conn.commit()
        return True, "Toutes les occupations ont été supprimées."
    except Exception as e:
        conn.rollback()
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def supprimer_toutes_donnees(utilisateur: str = "system") -> tuple[bool, str]:
    """Supprime toutes les données (réservations, occupations, journal). Les chambres sont préservées."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM reservations")
        conn.execute("DELETE FROM occupations")
        conn.execute("DELETE FROM journal_actions")
        conn.execute("UPDATE chambres SET etat = 'libre', etat_date = NULL, etat_commentaire = NULL")
        enregistrer_action(utilisateur, "suppression", "TOUTES les données supprimées", conn=conn)
        conn.commit()
        return True, "Toutes les données ont été supprimées. Les chambres restent enregistrées."
    except Exception as e:
        conn.rollback()
        return False, f"Erreur : {e}"
    finally:
        conn.close()


def regenerer_donnees_fictives(utilisateur: str = "system") -> tuple[bool, str]:
    """Supprime et régénère toutes les données fictives."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM reservations")
        conn.execute("DELETE FROM occupations")
        conn.execute("DELETE FROM journal_actions")
        conn.execute("DELETE FROM chambres")
        conn.execute("DELETE FROM sqlite_sequence")
        conn.commit()

        cursor = conn.cursor()
        _insert_seed_data(cursor, conn)

        enregistrer_action(utilisateur, "regeneration", "Données fictives régénérées", conn=conn)
        conn.commit()
        return True, "Données fictives régénérées avec succès."
    except Exception as e:
        conn.rollback()
        return False, f"Erreur : {e}"
    finally:
        conn.close()
