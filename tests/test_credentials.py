"""
tests/test_credentials.py - Tests unitaires pour credentials.py
"""

from __future__ import annotations

import unittest
import credentials


class TestCredentials(unittest.TestCase):
    def test_valid_admin_credentials(self):
        """Vérifie la validation des identifiants admin."""
        user = credentials.validate_credentials("admin", "admin")
        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "admin")
        self.assertEqual(user["role"], "admin")
        self.assertTrue(user["authenticated"])

    def test_valid_guest_credentials(self):
        """Vérifie la validation des identifiants guest."""
        user = credentials.validate_credentials("guest", "guest")
        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "guest")
        self.assertEqual(user["role"], "viewer")
        self.assertTrue(user["authenticated"])

    def test_invalid_password(self):
        """Vérifie l'échec avec un mauvais mot de passe."""
        user = credentials.validate_credentials("admin", "wrong_password")
        self.assertIsNone(user)

    def test_nonexistent_user(self):
        """Vérifie l'échec avec un utilisateur inexistant."""
        user = credentials.validate_credentials("unknown_user_123", "password")
        self.assertIsNone(user)

    def test_empty_or_none_credentials(self):
        """Vérifie que les identifiants vides ou None retournent None."""
        self.assertIsNone(credentials.validate_credentials("", "admin"))
        self.assertIsNone(credentials.validate_credentials("admin", ""))
        self.assertIsNone(credentials.validate_credentials(None, "admin"))
        self.assertIsNone(credentials.validate_credentials("admin", None))

    def test_add_and_validate_new_user(self):
        """Vérifie l'ajout d'un nouvel utilisateur et sa validation."""
        ok = credentials.add_user("receptionist", "secret123", "Réceptionniste 1", "staff")
        self.assertTrue(ok)

        user = credentials.validate_credentials("receptionist", "secret123")
        self.assertIsNotNone(user)
        self.assertEqual(user["display_name"], "Réceptionniste 1")
        self.assertEqual(user["role"], "staff")

    def test_hash_password_consistency(self):
        """Vérifie que le hachage est déterministe."""
        hash1 = credentials._hash_password("my_test_password")
        hash2 = credentials._hash_password("my_test_password")
        self.assertEqual(hash1, hash2)
        self.assertNotEqual(hash1, "my_test_password")


if __name__ == "__main__":
    unittest.main()
