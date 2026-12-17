import unittest

from ogrenci import Ogrenci


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        a, b = Ogrenci("Ali"), Ogrenci("Ece")
        a.not_ekle(100)
        self.assertEqual(b.notlar, [])
