import unittest

from siparis import odenecek


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(odenecek({"canta": 1}), 540)
        self.assertEqual(odenecek({"kalem": 1}), 52)
        self.assertEqual(odenecek({"canta": 2}, "yaz10"), 972)
