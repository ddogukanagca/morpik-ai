import unittest

from hesap import Hesap


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        h = Hesap(100)
        with self.assertRaises(ValueError):
            h.cek(200)
        self.assertEqual(h.bakiye, 100)
