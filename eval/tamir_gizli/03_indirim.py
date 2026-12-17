import unittest

from sepet import toplam


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(toplam([50], 0), 50)
        self.assertEqual(toplam([30, 20], 50), 25)
