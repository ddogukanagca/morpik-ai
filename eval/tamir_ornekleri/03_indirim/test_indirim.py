import unittest

from sepet import toplam


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(toplam([100, 100], 10), 180)
