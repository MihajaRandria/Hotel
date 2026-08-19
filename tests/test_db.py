"""
tests/test_db.py - Tests unitaires complets pour le module db.py
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta

# Utiliser une base de données temporaire isolée
TEST_DIR = tempfile.mkdtemp(prefix="hotel_test_")
TEST_DB_PATH = os.path.join(TEST_DIR, "test_hotel.db")
os.environ["HOTEL_DB_PATH"] = TEST_DB_PATH
os.environ["HOTEL_EXPORTS_DIR"] = os.path.join(TEST_DIR, "exports")
os.environ["HOTEL_LOGS_DIR"] = os.path.join(TEST_DIR, "logs")

import db


class TestDatabaseCRUD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.DB_PATH = TEST_DB_PATH
        db.EXPORTS_DIR = os.environ["HOTEL_EXPORTS_DIR"]
        db.LOGS_DIR = os.environ["HOTEL_LOGS_DIR"]
        db.ensure_db()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    def setUp(self):
        # Réinitialiser les données fictives pour chaque test
        db.regenerer_donnees_fictives("test_runner")

    def test_chambres_seeded(self):
        """Vérifie que les 10 chambres initiales sont créées."""
        chambres = db.get_all_chambres()
        self.assertEqual(len(chambres), 10)
        numeros = [c["numero"] for c in chambres]
        self.assertIn("101", numeros)
        self.assertIn("304", numeros)

    def test_ajouter_modifier_supprimer_chambre(self):
        """Vérifie le cycle de vie complet d'une chambre."""
        # 1. Ajout
        ok, msg = db.ajouter_chambre("999", "Suite Royale", 500000)
        self.assertTrue(ok)

        # Vérifier doublon
        ok_dup, _ = db.ajouter_chambre("999", "Standard", 100000)
        self.assertFalse(ok_dup)

        # 2. Récupération
        chambres = db.get_all_chambres()
        ch_999 = next(c for c in chambres if c["numero"] == "999")
        self.assertEqual(ch_999["type"], "Suite Royale")
        self.assertEqual(ch_999["prix"], 500000)
        self.assertEqual(ch_999["etat"], "libre")

        # 3. Modification
        ok_mod, _ = db.modifier_chambre(ch_999["id"], "999", "Suite Présidentielle", 600000)
        self.assertTrue(ok_mod)
        ch_mod = db.get_chambre_by_id(ch_999["id"])
        self.assertEqual(ch_mod["type"], "Suite Présidentielle")
        self.assertEqual(ch_mod["prix"], 600000)

        # 4. Modification de prix
        ok_prix, _ = db.modifier_prix_chambre(ch_999["id"], 650000)
        self.assertTrue(ok_prix)
        ch_prix = db.get_chambre_by_id(ch_999["id"])
        self.assertEqual(ch_prix["prix"], 650000)

        # 5. Supprimer
        ok_del, _ = db.supprimer_chambre(ch_999["id"])
        self.assertTrue(ok_del)
        self.assertIsNone(db.get_chambre_by_id(ch_999["id"]))

    def test_valider_cin(self):
        """Vérifie la validation du format CIN."""
        self.assertTrue(db.valider_cin("12345"))
        self.assertTrue(db.valider_cin("CIN001"))
        self.assertTrue(db.valider_cin("ABC123456789"))
        self.assertFalse(db.valider_cin("123"))  # trop court (< 5)
        self.assertFalse(db.valider_cin(""))     # vide
        self.assertFalse(db.valider_cin(None))   # None
        self.assertFalse(db.valider_cin("CIN-001"))  # tiret non alphanumérique

    def test_creer_et_annuler_reservation(self):
        """Vérifie la création, validation et annulation de réservation."""
        chambres = db.get_chambres_disponibles()
        self.assertTrue(len(chambres) > 0)
        chambre = chambres[0]

        today = datetime.today()
        entree = (today + timedelta(days=10)).strftime("%Y-%m-%d")
        sortie = (today + timedelta(days=13)).strftime("%Y-%m-%d")

        # 1. Création avec succès
        ok, msg = db.creer_reservation(
            chambre["id"], "Test Client", "CIN9999", entree, sortie, 360000, paiement_confirme=True
        )
        self.assertTrue(ok)

        # 2. Conflit de chevauchement sur les mêmes dates
        ok_conflit, msg_conflit = db.creer_reservation(
            chambre["id"], "Autre Client", "CIN8888", entree, sortie, 360000
        )
        self.assertFalse(ok_conflit)
        self.assertIn("Conflit", msg_conflit)

        # 3. Date dans le passé rejetée
        past_entree = (today - timedelta(days=5)).strftime("%Y-%m-%d")
        past_sortie = (today - timedelta(days=2)).strftime("%Y-%m-%d")
        ok_past, _ = db.creer_reservation(
            chambre["id"], "Client Passé", "CIN7777", past_entree, past_sortie, 200000
        )
        self.assertFalse(ok_past)

        # 4. Date entrée >= sortie rejetée
        ok_inv, _ = db.creer_reservation(
            chambre["id"], "Client Inversé", "CIN6666", sortie, entree, 200000
        )
        self.assertFalse(ok_inv)

        # 5. Annulation
        res_actives = [r for r in db.get_reservations_actives() if r["client_nom"] == "Test Client"]
        self.assertEqual(len(res_actives), 1)
        res_id = res_actives[0]["id"]

        ok_ann, _ = db.annuler_reservation(res_id, "test_user")
        self.assertTrue(ok_ann)

    def test_checkin_direct_et_checkout(self):
        """Vérifie le check-in direct et la libération (check-out)."""
        chambres = db.get_chambres_disponibles()
        chambre = chambres[0]
        today_str = datetime.today().strftime("%Y-%m-%d")
        sortie_prevue = (datetime.today() + timedelta(days=2)).strftime("%Y-%m-%d")

        # Check-in direct
        ok, msg = db.creer_occupation(
            chambre["id"], "Client Direct", "CIN55555",
            today_str, 240000, "test_user", date_sortie=sortie_prevue
        )
        self.assertTrue(ok)

        ch_occupee = db.get_chambre_by_id(chambre["id"])
        self.assertEqual(ch_occupee["etat"], "occupee")

        # Check-out
        ok_lib, msg_lib = db.liberer_chambre(chambre["id"], "test_user")
        self.assertTrue(ok_lib)

        ch_libre = db.get_chambre_by_id(chambre["id"])
        self.assertEqual(ch_libre["etat"], "libre")

    def test_checkin_from_reservation(self):
        """Vérifie le check-in à partir d'une réservation active."""
        res_actives = db.get_reservations_actives()
        self.assertTrue(len(res_actives) > 0)
        res = res_actives[0]

        ok, msg = db.checkin_from_reservation(res["id"], "test_user")
        self.assertTrue(ok)

        ch = db.get_chambre_by_id(res["chambre_id"])
        self.assertEqual(ch["etat"], "occupee")

    def test_maintenance_et_nettoyage(self):
        """Vérifie la mise en maintenance, nettoyage et remise en libre."""
        chambres = db.get_chambres_disponibles()
        chambre = chambres[0]

        # Maintenance
        ok_maint, _ = db.mettre_en_maintenance(chambre["id"], "Réparation climatisation", "test_user")
        self.assertTrue(ok_maint)
        ch_maint = db.get_chambre_by_id(chambre["id"])
        self.assertEqual(ch_maint["etat"], "maintenance")

        # Remise en libre
        ok_lib, _ = db.remettre_libre(chambre["id"], "test_user")
        self.assertTrue(ok_lib)
        self.assertEqual(db.get_chambre_by_id(chambre["id"])["etat"], "libre")

        # Nettoyage
        ok_net, _ = db.mettre_en_nettoyage(chambre["id"], "Désinfection standard", "test_user")
        self.assertTrue(ok_net)
        self.assertEqual(db.get_chambre_by_id(chambre["id"])["etat"], "nettoyage")

        # Remise en libre
        ok_lib2, _ = db.remettre_libre(chambre["id"], "test_user")
        self.assertTrue(ok_lib2)
        self.assertEqual(db.get_chambre_by_id(chambre["id"])["etat"], "libre")

    def test_journal_actions_logged(self):
        """Vérifie l'enregistrement et la lecture du journal d'audit."""
        db.enregistrer_action("admin_audit_user", "test_audit_action", "Détails de test pour audit")
        actions = db.get_journal_actions(50)
        self.assertTrue(len(actions) > 0)
        found = next((a for a in actions if a["action"] == "test_audit_action"), None)
        self.assertIsNotNone(found)
        self.assertEqual(found["utilisateur"], "admin_audit_user")
        self.assertEqual(found["details"], "Détails de test pour audit")


if __name__ == "__main__":
    unittest.main()
