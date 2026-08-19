"""
dashboard_db.py - Requêtes analytics (lecture seule, agrégation)
Fournit les données pour le tableau de bord, les graphiques et le journal d'audit.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any

from db import get_connection

logger = logging.getLogger(__name__)


# ===================== KPI =====================

def get_kpi_data() -> dict[str, Any]:
    """Retourne les données KPI pour le tableau de bord."""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) as cnt FROM chambres").fetchone()["cnt"]
        occupees = conn.execute("SELECT COUNT(*) as cnt FROM chambres WHERE etat = 'occupee'").fetchone()["cnt"]
        reservees = conn.execute("SELECT COUNT(*) as cnt FROM chambres WHERE etat = 'reservee'").fetchone()["cnt"]
        nettoyage = conn.execute("SELECT COUNT(*) as cnt FROM chambres WHERE etat = 'nettoyage'").fetchone()["cnt"]
        maintenance = conn.execute("SELECT COUNT(*) as cnt FROM chambres WHERE etat = 'maintenance'").fetchone()["cnt"]
        libres = conn.execute("SELECT COUNT(*) as cnt FROM chambres WHERE etat = 'libre'").fetchone()["cnt"]

        taux = (occupees / total * 100) if total > 0 else 0.0

        return {
            "total": total,
            "occupees": occupees,
            "reservees": reservees,
            "nettoyage": nettoyage,
            "maintenance": maintenance,
            "libres": libres,
            "taux_occupation": round(taux, 1),
        }
    finally:
        conn.close()


# ===================== BARRE EMPILÉE =====================

def get_stacked_bar_data(start_date: str | None = None, end_date: str | None = None) -> dict[str, int]:
    """Retourne les données pour la barre empilée (répartition par état en chambres-jours)."""
    conn = get_connection()
    try:
        if start_date and end_date:
            start = datetime.strptime(start_date, "%Y-%m-%d")
            end = datetime.strptime(end_date, "%Y-%m-%d")
            nb_jours = max(1, (end - start).days + 1)
        else:
            nb_jours = 30
            start = datetime.today() - timedelta(days=30)
            end = datetime.today()

        # Jours d'occupation réels
        occ_data = conn.execute("""
            SELECT chambre_id,
                   SUM(JULIANDAY(MIN(?, COALESCE(date_sortie, ?))) - JULIANDAY(MAX(?, date_entree))) as jours
            FROM occupations
            WHERE date(date_entree) <= ? AND (date(date_sortie) >= ? OR date_sortie IS NULL)
            GROUP BY chambre_id
        """, (end.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"),
              start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"),
              start.strftime("%Y-%m-%d"))).fetchall()

        jours_occupation = sum(max(0.0, r["jours"] or 0.0) for r in occ_data)

        # Jours de réservation réels
        res_data = conn.execute("""
            SELECT chambre_id,
                   SUM(JULIANDAY(MIN(?, date_sortie)) - JULIANDAY(MAX(?, date_entree))) as jours
            FROM reservations
            WHERE statut = 'active' AND date(date_entree) <= ? AND date(date_sortie) >= ?
            GROUP BY chambre_id
        """, (end.strftime("%Y-%m-%d"), start.strftime("%Y-%m-%d"),
              end.strftime("%Y-%m-%d"), start.strftime("%Y-%m-%d"))).fetchall()

        jours_reservation = sum(max(0.0, r["jours"] or 0.0) for r in res_data)

        # Données réelles pour nettoyage et maintenance
        chambres_nettoyage = conn.execute(
            "SELECT etat_date FROM chambres WHERE etat = 'nettoyage' AND etat_date IS NOT NULL"
        ).fetchall()

        chambres_maintenance = conn.execute(
            "SELECT etat_date FROM chambres WHERE etat = 'maintenance' AND etat_date IS NOT NULL"
        ).fetchall()

        today = datetime.today()
        jours_nettoyage = 0
        for c in chambres_nettoyage:
            try:
                etat_date_str = c["etat_date"][:10] if c["etat_date"] else ""
                etat_date = datetime.strptime(etat_date_str, "%Y-%m-%d")
                jours_nettoyage += max(1, (today - etat_date).days)
            except (ValueError, TypeError):
                jours_nettoyage += 1

        jours_maintenance = 0
        for c in chambres_maintenance:
            try:
                etat_date_str = c["etat_date"][:10] if c["etat_date"] else ""
                etat_date = datetime.strptime(etat_date_str, "%Y-%m-%d")
                jours_maintenance += max(1, (today - etat_date).days)
            except (ValueError, TypeError):
                jours_maintenance += 1

        total_chambres = conn.execute("SELECT COUNT(*) as cnt FROM chambres").fetchone()["cnt"]
        total_chambres_jours = total_chambres * nb_jours

        jours_libres = max(
            0,
            total_chambres_jours - int(jours_occupation) - int(jours_reservation)
            - jours_nettoyage - jours_maintenance
        )

        return {
            "occupation": round(jours_occupation),
            "reservation": round(jours_reservation),
            "libre": round(jours_libres),
            "nettoyage": round(jours_nettoyage),
            "maintenance": round(jours_maintenance),
        }
    except Exception as e:
        logger.error("Erreur get_stacked_bar_data : %s", e)
        return {"occupation": 0, "reservation": 0, "libre": 0, "nettoyage": 0, "maintenance": 0}
    finally:
        conn.close()


# ===================== REVENUS =====================

def get_revenus_par_jour(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """Retourne les revenus quotidiens pour la période."""
    conn = get_connection()
    try:
        if not start_date:
            start_date = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.today().strftime("%Y-%m-%d")

        rows = conn.execute("""
            SELECT date_entree, montant, chambre_id
            FROM occupations
            WHERE date(date_entree) BETWEEN ? AND ?
            ORDER BY date_entree
        """, (start_date, end_date)).fetchall()

        revenus: dict[str, float] = {}
        for r in rows:
            date_key = r["date_entree"][:10] if r["date_entree"] else ""
            if date_key:
                revenus[date_key] = revenus.get(date_key, 0.0) + (r["montant"] or 0.0)

        # Ajouter les réservations actives confirmées payées
        res_rows = conn.execute("""
            SELECT date_entree, montant
            FROM reservations
            WHERE paiement_confirme = 1 AND date(date_entree) BETWEEN ? AND ?
        """, (start_date, end_date)).fetchall()

        for r in res_rows:
            date_key = r["date_entree"][:10] if r["date_entree"] else ""
            if date_key:
                revenus[date_key] = revenus.get(date_key, 0.0) + (r["montant"] or 0.0)

        # Remplir tous les jours de la période
        result: list[dict[str, Any]] = []
        current = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        while current <= end:
            date_str = current.strftime("%Y-%m-%d")
            result.append({
                "date": date_str,
                "revenus": revenus.get(date_str, 0.0),
            })
            current += timedelta(days=1)

        return result
    except Exception as e:
        logger.error("Erreur get_revenus_par_jour : %s", e)
        return []
    finally:
        conn.close()


def get_revenus_par_chambre(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """Retourne les revenus par chambre (tri décroissant)."""
    conn = get_connection()
    try:
        if not start_date:
            start_date = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.today().strftime("%Y-%m-%d")

        rows = conn.execute("""
            SELECT c.numero, c.type, SUM(o.montant) as total_revenus
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE date(o.date_entree) BETWEEN ? AND ?
            GROUP BY o.chambre_id
            ORDER BY total_revenus DESC
        """, (start_date, end_date)).fetchall()

        return [dict(r) for r in rows]
    except Exception as e:
        logger.error("Erreur get_revenus_par_chambre : %s", e)
        return []
    finally:
        conn.close()


def get_clients_par_chambre(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """Retourne le nombre de clients distincts par chambre."""
    conn = get_connection()
    try:
        if not start_date:
            start_date = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.today().strftime("%Y-%m-%d")

        rows = conn.execute("""
            SELECT c.numero, c.type, COUNT(DISTINCT o.client_nom) as nb_clients
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE date(o.date_entree) BETWEEN ? AND ?
            GROUP BY o.chambre_id
            ORDER BY nb_clients DESC
        """, (start_date, end_date)).fetchall()

        return [dict(r) for r in rows]
    except Exception as e:
        logger.error("Erreur get_clients_par_chambre : %s", e)
        return []
    finally:
        conn.close()


# ===================== TENDANCE OCCUPATION =====================

def get_occupation_tendance(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """Retourne le taux d'occupation quotidien."""
    conn = get_connection()
    try:
        if not start_date:
            start_date = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.today().strftime("%Y-%m-%d")

        total_chambres = conn.execute("SELECT COUNT(*) as cnt FROM chambres").fetchone()["cnt"]

        rows = conn.execute("""
            SELECT date_entree, date_sortie, chambre_id
            FROM occupations
            WHERE date(date_entree) <= ? AND (date(date_sortie) >= ? OR date_sortie IS NULL)
        """, (end_date, start_date)).fetchall()

        result: list[dict[str, Any]] = []
        current = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")

        while current <= end:
            current_str = current.strftime("%Y-%m-%d")
            count = 0
            for r in rows:
                entree = r["date_entree"][:10] if r["date_entree"] else ""
                sortie = r["date_sortie"][:10] if r["date_sortie"] else "2099-12-31"
                if entree <= current_str <= sortie:
                    count += 1

            taux = (count / total_chambres * 100) if total_chambres > 0 else 0.0
            result.append({
                "date": current_str,
                "taux": round(taux, 1),
                "occupees": count,
            })
            current += timedelta(days=1)

        return result
    except Exception as e:
        logger.error("Erreur get_occupation_tendance : %s", e)
        return []
    finally:
        conn.close()


# ===================== GANTT =====================

def get_gantt_data(start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
    """Retourne les données pour le diagramme de Gantt."""
    conn = get_connection()
    try:
        today_str = datetime.today().strftime("%Y-%m-%d")
        if not start_date:
            first_day_current = datetime.today().replace(day=1)
            last_day_prev = first_day_current - timedelta(days=1)
            first_day_prev = last_day_prev.replace(day=1)
            start_date = first_day_prev.strftime("%Y-%m-%d")
        if not end_date:
            end_date = today_str

        tasks: list[dict[str, Any]] = []

        # Occupations
        occ_rows = conn.execute("""
            SELECT o.*, c.numero
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE date(o.date_entree) <= ? AND (date(o.date_sortie) >= ? OR o.date_sortie IS NULL)
        """, (end_date, start_date)).fetchall()

        for r in occ_rows:
            tasks.append({
                "chambre": r["numero"],
                "designation": "Occupation",
                "start": r["date_entree"][:10] if r["date_entree"] else today_str,
                "end": (r["date_sortie"][:10] if r["date_sortie"] else None) or today_str,
                "client": r["client_nom"],
                "statut": r["statut"],
            })

        # Réservations actives
        res_rows = conn.execute("""
            SELECT r.*, c.numero
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            WHERE r.statut = 'active' AND date(r.date_entree) <= ? AND date(r.date_sortie) >= ?
        """, (end_date, start_date)).fetchall()

        for r in res_rows:
            tasks.append({
                "chambre": r["numero"],
                "designation": "Réservation",
                "start": r["date_entree"][:10] if r["date_entree"] else today_str,
                "end": r["date_sortie"][:10] if r["date_sortie"] else today_str,
                "client": r["client_nom"],
                "statut": r["statut"],
            })

        # Maintenance
        maint_rows = conn.execute("""
            SELECT c.numero, c.etat_date, c.etat_commentaire
            FROM chambres c
            WHERE c.etat = 'maintenance' AND c.etat_date IS NOT NULL
        """).fetchall()

        for r in maint_rows:
            tasks.append({
                "chambre": r["numero"],
                "designation": "Maintenance",
                "start": r["etat_date"][:10] if r["etat_date"] else today_str,
                "end": today_str,
                "client": r["etat_commentaire"] or "",
                "statut": "en_cours",
            })

        # Nettoyage
        clean_rows = conn.execute("""
            SELECT c.numero, c.etat_date, c.etat_commentaire
            FROM chambres c
            WHERE c.etat = 'nettoyage' AND c.etat_date IS NOT NULL
        """).fetchall()

        for r in clean_rows:
            tasks.append({
                "chambre": r["numero"],
                "designation": "Nettoyage",
                "start": r["etat_date"][:10] if r["etat_date"] else today_str,
                "end": today_str,
                "client": r["etat_commentaire"] or "",
                "statut": "en_cours",
            })

        return tasks
    except Exception as e:
        logger.error("Erreur get_gantt_data : %s", e)
        return []
    finally:
        conn.close()


# ===================== TABLEAU D'AUDIT COMBINÉ =====================

def get_audit_data(
    start_date: str | None = None,
    end_date: str | None = None,
    filtres: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Retourne les données d'audit combinées (réservations, occupations, nettoyage, maintenance)."""
    conn = get_connection()
    try:
        if not start_date:
            start_date = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not end_date:
            end_date = datetime.today().strftime("%Y-%m-%d")

        result: list[dict[str, Any]] = []

        # Réservations
        res_rows = conn.execute("""
            SELECT r.id, r.client_nom, r.client_cin, r.date_entree, r.date_sortie,
                   r.statut, r.paiement_confirme, r.montant, r.date_creation,
                   c.numero, c.type, 'reservation' as source
            FROM reservations r
            JOIN chambres c ON r.chambre_id = c.id
            WHERE date(r.date_entree) BETWEEN ? AND ?
            ORDER BY r.date_creation DESC
        """, (start_date, end_date)).fetchall()

        for r in res_rows:
            result.append(dict(r))

        # Occupations
        occ_rows = conn.execute("""
            SELECT o.id, o.client_nom, o.client_cin, o.date_entree, o.date_sortie,
                   o.statut, o.montant, o.date_creation,
                   c.numero, c.type, 'occupation' as source
            FROM occupations o
            JOIN chambres c ON o.chambre_id = c.id
            WHERE date(o.date_entree) BETWEEN ? AND ?
            ORDER BY o.date_creation DESC
        """, (start_date, end_date)).fetchall()

        for r in occ_rows:
            d = dict(r)
            d["paiement_confirme"] = None
            result.append(d)

        # Chambres actuellement en nettoyage ou maintenance
        maint_net_rows = conn.execute("""
            SELECT c.id as chambre_id, c.numero, c.type, c.etat,
                   c.etat_date, c.etat_commentaire
            FROM chambres c
            WHERE c.etat IN ('nettoyage', 'maintenance')
              AND c.etat_date IS NOT NULL
              AND date(c.etat_date) BETWEEN ? AND ?
        """, (start_date, end_date)).fetchall()

        for r in maint_net_rows:
            etat_date_val = r["etat_date"] or ""
            d = {
                "id": None,
                "client_nom": "",
                "client_cin": "",
                "date_entree": etat_date_val,
                "date_sortie": "",
                "statut": "en_cours",
                "montant": 0.0,
                "date_creation": etat_date_val,
                "numero": r["numero"],
                "type": r["type"],
                "source": r["etat"],
                "paiement_confirme": None,
                "etat_commentaire": r["etat_commentaire"] or "",
            }
            result.append(d)

        # Journal des actions (fins de maintenance / nettoyage)
        journal_rows = conn.execute("""
            SELECT j.utilisateur, j.action, j.details, j.date_heure
            FROM journal_actions j
            WHERE j.action IN ('liberation_maintenance', 'nettoyage', 'maintenance')
              AND j.date_heure BETWEEN ? AND ?
            ORDER BY j.date_heure DESC
        """, (start_date, end_date + " 23:59:59")).fetchall()

        for r in journal_rows:
            action = r["action"]
            details = r["details"] or ""
            chambre_match = re.search(r'Chambre\s+(\S+)', details)
            numero = chambre_match.group(1) if chambre_match else ""

            if action == "liberation_maintenance":
                debut_match = re.search(r'DEBUT:(.*?)\s*\|', details)
                fin_match = re.search(r'FIN:(.*?)$', details)
                debut_activite = debut_match.group(1).strip() if debut_match else ""
                fin_activite = fin_match.group(1).strip() if fin_match else (r["date_heure"][:19] if r["date_heure"] else "")

                etat_source = "liberation_maintenance"
                if "était nettoyage" in details:
                    etat_source = "nettoyage"
                elif "était maintenance" in details:
                    etat_source = "maintenance"

                d = {
                    "id": None,
                    "client_nom": "",
                    "client_cin": "",
                    "date_entree": debut_activite,
                    "date_sortie": fin_activite,
                    "statut": "terminee",
                    "montant": 0.0,
                    "date_creation": debut_activite or (r["date_heure"][:19] if r["date_heure"] else ""),
                    "numero": numero,
                    "type": "",
                    "source": etat_source,
                    "paiement_confirme": None,
                    "etat_commentaire": details.split("|")[0].strip() if "|" in details else details,
                }
                result.append(d)

        # Filtres
        if filtres:
            if filtres.get("statut"):
                result = [row for row in result if row.get("statut") == filtres["statut"]]
            if filtres.get("source"):
                result = [row for row in result if row.get("source") == filtres["source"]]
            if filtres.get("client"):
                recherche_client = filtres["client"].lower()
                result = [row for row in result if recherche_client in (row.get("client_nom") or "").lower()]
            if filtres.get("chambre"):
                result = [row for row in result if row.get("numero") == filtres["chambre"]]

        return result
    except Exception as e:
        logger.error("Erreur get_audit_data : %s", e)
        return []
    finally:
        conn.close()
