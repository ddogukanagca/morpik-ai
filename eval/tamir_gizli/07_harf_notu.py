import unittest

from notlar import harf_notu


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(harf_notu(80), "B")
        self.assertEqual(harf_notu(70), "C")
        self.assertEqual(harf_notu(69), "F")
        self.assertEqual(harf_notu(95), "A")
