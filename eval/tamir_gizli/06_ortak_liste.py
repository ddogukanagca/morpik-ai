import unittest

from ogrenci import Ogrenci


class Gizli(unittest.TestCase):
    def test_davranis(self):
        x = Ogrenci("x", [50])
        x.not_ekle(70)
        self.assertEqual(x.ortalama(), 60)
        y = Ogrenci("y")
        y.not_ekle(1)
        self.assertEqual(Ogrenci("z").notlar, [])
