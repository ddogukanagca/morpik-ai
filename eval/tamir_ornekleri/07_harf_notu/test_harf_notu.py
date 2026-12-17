import unittest

from notlar import harf_notu


class Gorunen(unittest.TestCase):
    def test_davranis(self):
        self.assertEqual(harf_notu(90), "A")
