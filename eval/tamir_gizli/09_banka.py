import unittest

from hesap import Hesap


class Gizli(unittest.TestCase):
    def test_davranis(self):
        a, b = Hesap(50), Hesap(0)
        a.aktar(b, 50)
        self.assertEqual((a.bakiye, b.bakiye), (0, 50))
        with self.assertRaises(ValueError):
            a.aktar(b, 1)
        self.assertEqual((a.bakiye, b.bakiye, a.hareketler), (0, 50, [("cek", 50)]))
