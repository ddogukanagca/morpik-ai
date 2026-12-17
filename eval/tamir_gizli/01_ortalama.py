import unittest

from hesap import ortalama


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(ortalama([10]), 10)
        self.assertEqual(ortalama([1, 2, 3, 4]), 2.5)
