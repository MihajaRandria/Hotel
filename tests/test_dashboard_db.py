"""
tests/test_dashboard_db.py - Tests unitaires pour dashboard_db.py (Analytics & Audit)
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta

# Utiliser une base de données temporaire isolée
TEST_DIR = tempfile.mkdtemp(prefix="hotel_dash_test_")
TEST_DB_PATH = os.path.join(TEST_DIR, "test_hotel.db")
os.environ["HOTEL_DB_PATH"] = TEST_DB_PATH
os.environ["HOTEL_EXPORTS_DIR"] = os.path.join(TEST_DIR, "exports")
os.environ["HOTEL_LOGS_DIR"] = os.path.join(TEST_DIR, "logs")

import db
import dashboard_db


class TestDashboardDB(unittest.TestCase):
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
        db.regenerer_donnees_fictives("test_runner")

    def test_get_kpi_data(self):
        """Vérifie le calcul des KPI (total, occupées, réservées, taux)."""
        kpi = dashboard_db.get_kpi_data()
        self.assertEqual(kpi["total"], 10)
        self.assertGreaterEqual(kpi["occupees"], 0)
        self.assertGreaterEqual(kpi["reservees"], 0)
        self.assertGreaterEqual(kpi["taux_occupation"], 0.0)
        self.assertLessEqual(kpi["taux_occupation"], 100.0)

    def test_get_stacked_bar_data(self):
        """Vérifie la répartition du temps par état."""
        start = (datetime.today() - timedelta(days=15)).strftime("%Y-%m-%d")
        end = datetime.today().strftime("%Y-%m-%d")

        data = dashboard_db.get_stacked_bar_data(start, end)
        self.assertIn("occupation", data)
        self.assertIn("reservation", data)
        self.assertIn("libre", data)
        self.assertIn("nettoyage", data)
        self.assertIn("maintenance", data)
        self.assertGreater(data["occupation"] + data["reservation"] + data["libre"], 0)

    def test_get_revenus_par_jour(self):
        """Vérifie les revenus quotidiens."""
        start = (datetime.today() - timedelta(days=7)).strftime("%Y-%m-%d")
        end = datetime.today().strftime("%Y-%m-%d")

        revenus = dashboard_db.get_revenus_par_jour(start, end)
        self.assertEqual(len(revenus), 8)  # 7 jours d'intervalle = 8 jours inclus
        self.assertIn("date", revenus[0])
        self.assertIn("revenus", revenus[0])

    def test_get_revenus_par_chambre(self):
        """Vérifie les revenus par chambre."""
        rev_chambres = dashboard_db.get_revenus_par_chambre()
        self.assertIsInstance(rev_chambres, list)
        if rev_chambres:
            self.assertIn("numero", rev_chambres[0])
            self.assertIn("total_revenus", rev_chambres[0])

    def test_get_clients_par_chambre(self):
        """Vérifie le comptage des clients distincts par chambre."""
        clients = dashboard_db.get_clients_par_chambre()
        self.assertIsInstance(clients, list)
        if clients:
            self.assertIn("numero", clients[0])
            self.assertIn("nb_clients", clients[0])

    def test_get_occupation_tendance(self):
        """Vérifie le calcul de la courbe de tendance d'occupation."""
        start = (datetime.today() - timedelta(days=5)).strftime("%Y-%m-%d")
        end = datetime.today().strftime("%Y-%m-%d")

        tendance = dashboard_db.get_occupation_tendance(start, end)
        self.assertEqual(len(tendance), 6)
        self.assertIn("taux", tendance[0])
        self.assertIn("occupees", tendance[0])

    def test_get_gantt_data(self):
        """Vérifie la génération des tâches du diagramme de Gantt."""
        tasks = dashboard_db.get_gantt_data()
        self.assertIsInstance(tasks, list)
        self.assertGreater(len(tasks), 0)
        task = tasks[0]
        self.assertIn("chambre", task)
        self.assertIn("designation", task)
        self.assertIn("start", task)
        self.assertIn("end", task)

    def test_get_audit_data_and_filters(self):
        """Vérifie la récupération et les filtres du journal d'audit."""
        start = (datetime.today() - timedelta(days=60)).strftime("%Y-%m-%d")
        end = (datetime.today() + timedelta(days=30)).strftime("%Y-%m-%d")

        all_audit = dashboard_db.get_audit_data(start, end)
        self.assertGreater(len(all_audit), 0)

        # Filtre par source : reservation
        res_only = dashboard_db.get_audit_data(start, end, filtres={"source": "reservation"})
        for row in res_only:
            self.assertEqual(row["source"], "reservation")

        # Filtre par statut : terminee
        term_only = dashboard_db.get_audit_data(start, end, filtres={"statut": "terminee"})
        for row in term_only:
            self.assertEqual(row["statut"], "terminee")


if __name__ == "__main__":
    unittest.main()
