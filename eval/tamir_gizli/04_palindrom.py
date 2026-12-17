import unittest

from metin import palindrom_mu


class Gizli(unittest.TestCase):
    def test_davranis(self):
        self.assertTrue(palindrom_mu("Kayak"))
        self.assertFalse(palindrom_mu("Morpik"))
