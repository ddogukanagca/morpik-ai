import unittest

from hesap import ortalama


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(ortalama([2, 4, 6]), 4)
