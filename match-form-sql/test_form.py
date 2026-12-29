import sqlite3
import unittest
from form import EXAMPLE, form


class FormTests(unittest.TestCase):
    def test_recent(self):
        self.assertEqual(form(reversed(EXAMPLE), 5), (5, 13, 2.6))

    def test_all(self):
        self.assertEqual(form(EXAMPLE, 10), (10, 15, 1.5))

    def test_invalid_window(self):
        for n in (0, -1, 11, 1.5, True):
            with self.assertRaises(ValueError):
                form(EXAMPLE, n)

    def test_bad_data(self):
        for extra in [(10, 1, 1), (11, -1, 0), (11, None, 1), (11, 1.5, 0)]:
            with self.assertRaises(sqlite3.IntegrityError):
                form(EXAMPLE + [extra], 5)
